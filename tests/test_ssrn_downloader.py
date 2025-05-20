import unittest
from unittest.mock import patch, MagicMock
from ssrn_downloader import SsrnDownloader

class TestSsrnDownloader(unittest.IsolatedAsyncioTestCase):

    @patch('playwright.async_api.async_playwright')
    @patch('aiofiles.open')
    @patch('aiofiles.os.rename')
    async def test_download_pdf(self, mock_rename, mock_open, mock_playwright):
        downloader = SsrnDownloader()
        mock_browser = MagicMock()
        mock_page = MagicMock()
        mock_download_event = MagicMock()
        
        # Set up mock for playwright
        mock_playwright.return_value.__aenter__.return_value.chromium.launch.return_value = mock_browser
        mock_browser.new_context.return_value.new_page.return_value = mock_page

        # Mock download event and response
        download_event = MagicMock()
        download_event.wait.return_value = None
        mock_page.on.return_value = download_event

        result = await downloader.download_pdf('https://ssrn.com/abstract=1234')

        # Assertions
        self.assertTrue(result)
        mock_playwright.assert_called_once()
        mock_browser.new_context.assert_called_once()
        mock_page.on.assert_called_once_with('download', download_event)

if __name__ == "__main__":
    unittest.main()