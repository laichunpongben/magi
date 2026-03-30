# scout.py

import asyncio
import urllib.parse
import random
import json
from typing import List, Dict

from playwright.async_api import async_playwright, TimeoutError as PlaywrightTimeoutError
from utils.http_helper import USER_AGENTS  # Ensure this contains a diverse list of user agents
from utils.logging_helper import logger


class Scout:
    """
    A class to perform Google searches and retrieve top search results using Playwright.
    """

    def __init__(self):
        """
        Initializes the Scout instance.
        """
        self.playwright = None
        self.browser = None
        self.context = None
        self._init_lock = asyncio.Lock()

    async def __aenter__(self):
        """
        Asynchronous context manager entry.
        Initializes Playwright and launches the browser.
        """
        if self.playwright and self.browser and self.context:
            return self
        async with self._init_lock:
            if not self.playwright:
                self.playwright = await async_playwright().start()
                logger.debug("Playwright started.")

            if not self.browser:
                # Select a random user agent
                self.user_agent = random.choice(USER_AGENTS)

                # Launch the browser with additional arguments to mimic a real browser
                self.browser = await self.playwright.chromium.launch(
                    headless=True,
                    args=[
                        "--disable-gpu",
                        "--no-sandbox",
                        "--disable-blink-features=AutomationControlled"
                    ]
                )
                logger.debug("Browser launched with headless mode.")

            if not self.context:
                # Create a new browser context with the selected user agent
                self.context = await self.browser.new_context(
                    user_agent=self.user_agent,
                    viewport={'width': 1280, 'height': 800},
                    ignore_https_errors=True,
                    # Optional: Add proxy settings if needed
                    # proxy={"server": "http://myproxy.com:3128"}
                )
                logger.debug("Browser context created with user-agent: %s", self.user_agent)

        return self

    async def __aexit__(self, exc_type, exc, tb):
        try:
            if self.context:
                await self.context.close()
                logger.debug("Browser context closed.")
        except Exception as e:
            logger.warning(f"Exception during context.close(): {e}")

        try:
            if self.browser:
                await self.browser.close()
                logger.debug("Browser closed.")
        except Exception as e:
            logger.warning(f"Exception during browser.close(): {e}")

        try:
            if self.playwright:
                await self.playwright.stop()
                logger.debug("Playwright stopped.")
        except Exception as e:
            logger.warning(f"Exception during playwright.stop(): {e}")

    async def google_search(
        self,
        query: str,
        max_results: int = 10,
        max_retries: int = 3
    ) -> List[Dict[str, str]]:
        """
        Perform a Google search and retrieve the top results.

        :param query: Search query string.
        :param max_results: Maximum number of search results to retrieve.
        :param max_retries: Number of retry attempts in case of failure.
        :return: List of dictionaries containing 'title' and 'url' for each result.
        """
        results = []
        delay_between_retries = 2  # Seconds

        # Encode the query for URL
        encoded_query = urllib.parse.quote_plus(query)
        search_url = f"https://www.google.com/search?q={encoded_query}&num={max_results}"

        for attempt in range(1, max_retries + 1):
            try:
                logger.debug(f"Attempt {attempt}: Navigating to {search_url}")
                page = await self.context.new_page()

                # Navigate directly to the search results page
                await page.goto(search_url, wait_until="domcontentloaded", timeout=10000)  # 20 seconds
                logger.debug("Page loaded successfully.")

                # Introduce a random delay to mimic human behavior
                await asyncio.sleep(random.uniform(1, 3))

                # Use Playwright's Locator API to find search result elements
                # Refined selector to target only organic results
                # Organic results typically have 'a' tags containing 'h3' within 'div.g'
                search_result_locators = page.locator('div#search div.g a > h3')

                count = await search_result_locators.count()
                logger.debug(f"Found {count} potential search results on attempt {attempt}.")

                for i in range(count):
                    if len(results) >= max_results:
                        break

                    h3_locator = search_result_locators.nth(i)
                    try:
                        title = await h3_locator.inner_text()
                    except PlaywrightTimeoutError:
                        logger.warning(f"Timeout while retrieving title for result {i+1}. Skipping.")
                        continue

                    # Get the href of the closest 'a' parent
                    a_locator = h3_locator.locator('..')
                    href = await a_locator.get_attribute('href')

                    # Basic validation to ensure href is a valid URL
                    if href and href.startswith('http'):
                        results.append({'title': title, 'url': href})
                        logger.debug(f"Captured Result {len(results)}: {title}\n   {href}\n")
                    else:
                        logger.debug(f"Skipped Result {i+1}: Invalid or non-http URL.")

                await page.close()
                logger.debug("Page closed after extraction.")

                if results:
                    logger.debug(f"Successfully retrieved {len(results)} results on attempt {attempt}.")
                    return results
                else:
                    logger.debug(f"No valid results found on attempt {attempt}.")

            except PlaywrightTimeoutError as e:
                logger.error(f"TimeoutError on attempt {attempt}: {e}")
            except Exception as e:
                logger.error(f"Error on attempt {attempt}: {e}")

            if attempt < max_retries:
                logger.warning(f"Retrying in {delay_between_retries} seconds...\n")
                await asyncio.sleep(delay_between_retries)
            else:
                logger.warning("Max retries reached. Exiting.\n")

        return results  # May be empty if all retries failed


def main():
    query = "The Seasonal Decomposition of Time Series"
    # query = "Rationality, Reasoning, and Robustness in Large Language Models"
    # query = "Develop LSTM Models for Time Series Forecasting"

    async def run_search():
        async with Scout() as scout:
            top_results = await scout.google_search(query, max_results=10)

            if not top_results:
                logger.warning("No results found.")
                return

            logger.debug("Top 10 Google Search Results:")
            logger.debug(json.dumps(top_results, indent=2))

    try:
        asyncio.run(run_search())
    except Exception as e:
        logger.error(f"An unexpected error occurred: {e}")


if __name__ == "__main__":
    main()
