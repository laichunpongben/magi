# repository_base.py

import os
import re
from abc import ABC, abstractmethod
from typing import Optional

import aiohttp
import aiofiles

from utils.logging_helper import logger
from utils.text_helper import similar
from config import DATA_FOLDER

class RepositoryBase(ABC):
    """
    A single base class that handles both:
      - Title verification
      - PDF downloading

    Subclasses must provide:
      - self.paper_id_pattern
      - self.abstract_base_url
      - self.pdf_base_url
      - extract_paper_id(url)
      - _extract_title_from_abstract_html(abstract_url)
      - check_duplicate(paper_id)
      - (optional) customize _get_download_url(paper_id) or _download(url)
    """

    def __init__(
        self, 
        name: str, 
        paper_id_pattern: str, 
        abstract_base_url: str, 
        pdf_base_url: str,
        download_path: str = DATA_FOLDER
    ):
        self.name = name
        self.paper_id_pattern = paper_id_pattern
        self.abstract_base_url = abstract_base_url
        self.pdf_base_url = pdf_base_url
        self.download_path = download_path

        # Ensure download directory exists
        os.makedirs(self.download_path, exist_ok=True)

    @abstractmethod
    def extract_paper_id(self, url: str) -> str:
        """Extract paper ID from the URL."""
        pass

    @abstractmethod
    async def _extract_title_from_abstract_html(self, abstract_url: str) -> str:
        """Scrape the paper title from the repository's abstract page."""
        pass

    @abstractmethod
    async def check_duplicate(self, paper_id: str) -> bool:
        """Check if the PDF is already downloaded."""
        pass

    def _get_download_url(self, paper_id: str) -> str:
        """Default method to build the PDF download URL; subclasses can override."""
        return self.pdf_base_url.format(paper_id)

    @abstractmethod
    async def _download(self, url: str) -> bool:
        """
        Perform the actual download of the PDF to disk.
        Subclasses can override for custom logic.
        """
        pass

    # -------------------------------------------------------------------------
    # VERIFICATION LOGIC
    # -------------------------------------------------------------------------

    async def verify_title(self, url: str, reference_title: str) -> Optional[bool]:
        """
        Extract the paper_id from the URL and load the abstract page.
        Compare the scraped title vs. reference_title using 'similar(...)'.
        """
        paper_id = self.extract_paper_id(url)
        if not paper_id:
            logger.warning(f"Could not extract paper ID from: {url}")
            return False

        abstract_url = self.abstract_base_url.format(paper_id)
        abstract_title = await self._extract_title_from_abstract_html(abstract_url)
        if abstract_title is None:
            logger.warning(f"Unexpected error from abstract page: {abstract_url}")
            return None
        elif not abstract_title:
            logger.warning(f"Could not extract title from abstract page: {abstract_url}")
            return False

        # Compare similarity
        if similar(reference_title, abstract_title) > 0.8:
            logger.debug(f"Title matched: reference={reference_title}, abstract={abstract_title}")
            return True
        else:
            logger.warning(
                f"Title mismatch. reference={reference_title} vs abstract={abstract_title}"
            )
            return False

    # -------------------------------------------------------------------------
    # DOWNLOAD LOGIC
    # -------------------------------------------------------------------------

    async def download_pdf(self, reference) -> bool:
        """
        High-level method to download a PDF, assuming 'reference' has:
          - .verified (bool) 
          - .url (str)
          - .title (str)
        Only proceed if verified == True.
        """
        if not reference.verified:
            logger.debug(f"Skipping download; reference not verified: {reference.title}")
            return False

        paper_id = self.extract_paper_id(reference.url)
        if not paper_id:
            logger.warning(f"Invalid paper ID for URL: {reference.url}")
            return False

        # Check if file is already downloaded
        if await self.check_duplicate(paper_id):
            logger.debug(f"Skipping download; PDF already saved for {paper_id}")
            return True

        download_url = self._get_download_url(paper_id)
        return await self._download(download_url)
