# ssrn.py

import os
import re
import random
import asyncio
from typing import Optional

import aiofiles
import aiofiles.os
from playwright.async_api import async_playwright, TimeoutError as PlaywrightTimeoutError

from .repository_base import RepositoryBase
from utils.http_helper import USER_AGENTS
from utils.logging_helper import logger
from config import DATA_FOLDER


class Ssrn(RepositoryBase):
    def __init__(self, download_path: str = DATA_FOLDER):
        super().__init__(
            name="ssrn",
            paper_id_pattern=r'^https?://(?:www\.)?ssrn\.com/abstract=(\d+)$|^https?://papers\.ssrn\.com/sol3/papers\.cfm\?abstract_id=(\d+)$',
            abstract_base_url="https://papers.ssrn.com/sol3/papers.cfm?abstract_id={}",
            pdf_base_url=None,
            download_path=download_path,
        )
        # Initialize Playwright browser once for the downloader instance
        self.playwright = None
        self.browser = None
        self._init_lock = asyncio.Lock()

    async def initialize_playwright(self):
        """Initialize Playwright browser with reduced logging."""
        if self.playwright and self.browser:
            return
        async with self._init_lock:
            if not self.playwright:
                self.playwright = await async_playwright().start()
                logger.debug("Playwright started.")
            if not self.browser:
                logger.debug("Launching browser with reduced logging.")
                self.browser = await self.playwright.chromium.launch(
                    headless=True,
                    args=["--log-level=2"]  # Set log level to ERROR
                )
                logger.debug("Browser launched with reduced logging.")

    async def close_playwright(self):
        """Close Playwright browser."""
        if self.browser:
            await self.browser.close()
            self.browser = None
            logger.debug("Browser closed.")
        if self.playwright:
            await self.playwright.stop()
            self.playwright = None
            logger.debug("Playwright stopped.")

    async def __aenter__(self):
        """Support async context management."""
        await self.initialize_playwright()
        return self

    async def __aexit__(self, exc_type, exc, tb):
        """Ensure Playwright is properly closed."""
        await self.close_playwright()

    def extract_paper_id(self, url: str) -> str:
        match = re.fullmatch(self.paper_id_pattern, url)
        if match:
            return match.group(1) or match.group(2)
        return None

    async def _is_oops_page(self, page) -> bool:
        """
        Check if the current page is an Oops! error page.
        """
        try:
            # Selector based on the h1 element with text "Oops!"
            oops_selector = 'h1:has-text("Oops!")'
            await page.wait_for_selector(oops_selector, timeout=5000)  # 5 seconds timeout
            return True
        except PlaywrightTimeoutError:
            return False
        except Exception as e:
            logger.error(f"Error checking for Oops! page: {e}")
            return False

    async def _extract_title_from_abstract_html(self, abstract_url: str) -> Optional[str]:
        """
        Extract the title from the SSRN abstract page using Playwright.
        """
        max_retries = 3
        backoff_factor = 2
        delay = 1  # Initial delay in seconds

        for attempt in range(1, max_retries + 1):
            try:
                await self.initialize_playwright()
                context = await self.browser.new_context(
                    user_agent=random.choice(USER_AGENTS),
                    viewport={'width': 1280, 'height': 800},
                    ignore_https_errors=True,
                )
                page = await context.new_page()

                logger.debug(f"Navigating to URL: {abstract_url}")
                response = await page.goto(abstract_url, timeout=30000)  # 30 seconds timeout
                if not response or not response.ok:
                    if response and response.status in [400, 404, 410]:
                        logger.warning(f"Failed to navigate to {abstract_url}. Status: {response.status}")
                        await context.close()
                        return ""
                    else:
                        logger.warning(f"Unexpected error navigating to {abstract_url}. Status: {response.status if response else 'No Response'}")
                        await context.close()
                        return None

                # Check if the page is an Oops! error page
                if await self._is_oops_page(page):
                    logger.warning(f"Page {abstract_url} contains Oops! element, treating as 404.")
                    await context.close()
                    return ""

                # Wait for the title element to load
                try:
                    await page.wait_for_selector('div.box-container.box-abstract-main h1', timeout=10000)  # 10 seconds
                    title_element = await page.query_selector('div.box-container.box-abstract-main h1')
                    if title_element:
                        title = (await title_element.inner_text()).strip()
                        logger.debug(f"Extracted title: {title}")
                        await context.close()
                        # Respectful delay to avoid rate limiting
                        await asyncio.sleep(random.uniform(1, 3))
                        return title
                    else:
                        logger.warning(f"Title element not found at {abstract_url}.")
                except PlaywrightTimeoutError:
                    logger.warning(f"Timeout while waiting for title element at {abstract_url}.")

                await context.close()

            except Exception as e:
                logger.error(f"Error extracting title on attempt {attempt} for {abstract_url}: {e}")

            if attempt < max_retries:
                sleep_time = delay * (backoff_factor ** (attempt - 1))
                logger.info(f"Retrying in {sleep_time} seconds...")
                await asyncio.sleep(sleep_time)
            else:
                logger.error(f"Failed to extract title from {abstract_url} after {max_retries} attempts.")

        return None

    async def check_duplicate(self, paper_id: str) -> bool:
        pdf_filename = os.path.join(self.download_path, f"ssrn-{paper_id}.pdf")
        return await aiofiles.os.path.exists(pdf_filename)

    def _get_download_url(self, paper_id: str) -> str:
        # SSRN does not provide a direct PDF download URL; handled via Playwright
        return self.abstract_base_url.format(paper_id)

    async def _download(self, url: str) -> bool:
        """
        Download the PDF from SSRN using Playwright by navigating the website,
        accepting consent, and clicking the download button.
        """
        success = False
        abstract_id = self.extract_paper_id(url)

        if not abstract_id:
            logger.error(f"Invalid abstract ID extracted from URL: {url}")
            return False

        max_retries = 3
        backoff_factor = 2
        delay = 1  # Initial delay in seconds

        for attempt in range(1, max_retries + 1):
            try:
                await self.initialize_playwright()
                context = await self.browser.new_context(
                    user_agent=random.choice(USER_AGENTS),
                    viewport={'width': 1280, 'height': 800},
                    ignore_https_errors=True,
                )
                page = await context.new_page()

                download_event = asyncio.Event()
                downloaded_filename = None

                # Thread-safety note: success and downloaded_filename are set only
                # inside handle_download, and the caller awaits download_event before
                # reading them, so the Event provides the necessary synchronization.
                async def handle_download(download):
                    nonlocal downloaded_filename, success
                    try:
                        filename = f"ssrn-{abstract_id}.pdf"
                        await download.save_as(os.path.join(self.download_path, filename))
                        downloaded_filename = filename
                        success = True
                        download_event.set()
                        logger.debug(f"Download saved as {filename}")
                    except Exception as e:
                        logger.error(f"Download failed: {e}")
                        download_event.set()

                page.on('download', handle_download)

                logger.info(f"Navigating to URL: {url}")
                response = await page.goto(url, timeout=30000)  # 30 seconds timeout
                if not response or not response.ok:
                    logger.warning(f"Failed to navigate to {url}. Status: {response.status if response else 'No Response'}")
                    await context.close()
                    return False

                # Check if the page is an Oops! error page
                if await self._is_oops_page(page):
                    logger.warning(f"Page {url} contains Oops! element, treating as 404.")
                    await context.close()
                    return False

                # Wait for the consent banner and click "accept" if present
                consent_button = page.locator('button#onetrust-accept-btn-handler')
                try:
                    if await consent_button.is_visible(timeout=5000):  # 5 seconds timeout
                        logger.info("Consent banner detected. Accepting consent.")
                        await consent_button.click()
                        # Respectful delay
                        await asyncio.sleep(random.uniform(1, 2))
                    else:
                        logger.info("Consent banner not present.")
                except PlaywrightTimeoutError:
                    logger.info("Consent banner not present or not interactable.")
                except Exception as e:
                    logger.error(f"Error interacting with consent banner: {e}")

                # Use the original download button selector
                download_button_selector = f'a.button-link.primary[data-abstract-id="{abstract_id}"]'

                logger.debug(f"Looking for the download button with selector: {download_button_selector}")
                download_buttons = page.locator(download_button_selector)
                button_count = await download_buttons.count()
                logger.debug(f"Number of matching download buttons found: {button_count}")

                if button_count == 0:
                    logger.warning("Download button not found with the specified selector.")
                    await context.close()
                    return False

                # Click the first matching 'Download This Paper' button
                download_button = download_buttons.nth(0)
                logger.debug("Clicking the download button.")
                try:
                    await download_button.click()
                except Exception as e:
                    logger.error(f"Failed to click the download button: {e}")
                    await context.close()
                    return False

                logger.info("Waiting for the download to complete...")
                try:
                    # Wait for the download to complete with a timeout
                    await asyncio.wait_for(download_event.wait(), timeout=60)  # 60 seconds timeout
                    if success:
                        logger.info(f"Download complete: {downloaded_filename}")
                    else:
                        logger.error("SSRN download failed.")
                except asyncio.TimeoutError:
                    logger.error("Download did not complete within the expected time.")

                # Close the context
                await context.close()

                if success:
                    # Respectful delay to avoid rate limiting
                    await asyncio.sleep(random.uniform(2, 5))
                    return True

            except Exception as e:
                logger.error(f"Error during download on attempt {attempt} for {url}: {e}")

            if attempt < max_retries:
                sleep_time = delay * (backoff_factor ** (attempt - 1))
                logger.info(f"Retrying download in {sleep_time} seconds...")
                await asyncio.sleep(sleep_time)
            else:
                logger.error(f"Failed to download from {url} after {max_retries} attempts.")

        return success
