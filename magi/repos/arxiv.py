# arxiv.py

import os
import re
import random
from pathlib import Path, PurePath
from typing import Optional

import aiofiles
import aiofiles.os
import aiohttp
from bs4 import BeautifulSoup

from .repository_base import RepositoryBase
from utils.http_helper import USER_AGENTS
from utils.logging_helper import logger
from config import DATA_FOLDER


class Arxiv(RepositoryBase):
    def __init__(self, download_path: str = DATA_FOLDER):
        super().__init__(
            name="arxiv",
            paper_id_pattern=r'^https?://arxiv\.org/(?:pdf|html|abs)/(\d{4}\.\d{4,5}(?:v\d+)?)/?',
            abstract_base_url="https://arxiv.org/abs/{}",
            pdf_base_url="https://arxiv.org/pdf/{}",
            download_path=download_path
        )
        self.session: Optional[aiohttp.ClientSession] = None

    async def __aenter__(self):
        if not self.session:
            self.session = aiohttp.ClientSession()
            logger.debug("Arxiv ClientSession initialized.")
        return self

    async def __aexit__(self, exc_type, exc, tb):
        if self.session:
            await self.session.close()
            self.session = None
            logger.debug("Arxiv ClientSession closed.")

    def extract_paper_id(self, url: str) -> str:
        match = re.fullmatch(self.paper_id_pattern, url)
        if match:
            return match.group(1)
        return None

    async def _get_random_user_agent(self) -> str:
        """Select a random User-Agent from the list."""
        return random.choice(USER_AGENTS)

    async def _make_request(self, url: str) -> Optional[aiohttp.ClientResponse]:
        """
        Helper method to make HTTP GET requests with a rotated User-Agent.
        Returns the response object if the request is successful, else None.
        """
        if not self.session:
            logger.error("ClientSession is not initialized. Use 'async with' to manage the context.")
            return None

        headers = {
            'User-Agent': await self._get_random_user_agent()
        }

        try:
            response = await self.session.get(url, headers=headers)
            return response
        except aiohttp.ClientError as e:
            logger.error(f"HTTP request failed for {url}: {e}")
            return None

    async def _extract_title_from_abstract_html(self, abstract_url: str) -> Optional[str]:
        logger.debug(f"Extracting title from ArXiv abstract page: {abstract_url}")
        response = await self._make_request(abstract_url)
        if response is None:
            return None

        async with response:
            if response.status == 200:
                html_content = await response.text()
                soup = BeautifulSoup(html_content, 'html.parser')
                title_element = soup.find('h1', {'class': 'title mathjax'})
                if title_element:
                    return title_element.get_text(strip=True).replace('Title:', '').strip()
            elif response.status in [400, 404, 410]:
                return ""
            else:
                logger.error(f"Unexpected status code {response.status} for URL: {abstract_url}")
                return None
        return None

    async def check_duplicate(self, paper_id: str) -> bool:
        pdf_filename = os.path.join(self.download_path, f"{paper_id}.pdf")
        exists = await aiofiles.os.path.exists(pdf_filename)
        logger.debug(f"Check duplicate for {pdf_filename}: {exists}")
        return exists

    def _get_download_url(self, paper_id: str) -> str:
        return self.pdf_base_url.format(paper_id)

    async def _download(self, url: str) -> bool:
        logger.info(f"Downloading reference: {url}")
        response = await self._make_request(url)
        if response is None:
            logger.error(f"Failed to make request to {url}")
            return False

        async with response:
            if response.status == 200:
                filename = PurePath(url.split('/')[-1]).name
                pdf_path = Path(self.download_path).resolve() / f"{filename}.pdf"
                if not str(pdf_path).startswith(str(Path(self.download_path).resolve())):
                    raise ValueError(f"Path traversal detected: {filename}")
                pdf_filename = str(pdf_path)
                try:
                    async with aiofiles.open(pdf_filename, 'wb') as f:
                        content = await response.read()
                        await f.write(content)
                    logger.debug(f"Downloaded PDF to {pdf_filename}")
                    return True
                except Exception as e:
                    logger.error(f"Error saving PDF from {url}: {e}")
                    return False
            else:
                logger.error(f"Failed to download PDF from: {url}, status={response.status}")
                return False
