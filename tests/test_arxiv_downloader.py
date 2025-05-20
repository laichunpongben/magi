import unittest
from unittest.mock import patch, MagicMock
from arxiv_downloader import ArxivDownloader

class TestArxivDownloader(unittest.IsolatedAsyncioTestCase):

    @patch('aiohttp.ClientSession')
    @patch('aiofiles.os.path.exists')
    @patch('aiofiles.open')
    @patch('aiofiles.os.rename')
    async def test_download_pdf(self, mock_rename, mock_open, mock_exists, mock_client):
        downloader = ArxivDownloader()

        # Mock responses
        mock_exists.return_value = False  # Ensure the file doesn't exist
        mock_response = MagicMock()
        mock_response.status = 200  # Simulate a successful HTTP response
        mock_response.read.return_value = b"PDF data"  # Simulate the PDF content

        # Mock the client session's context manager behavior
        mock_client.return_value.__aenter__.return_value = mock_response

        # Test download
        result = await downloader.download_pdf('1234.56789')

        # Assertions
        self.assertTrue(result)  # Ensure the result is True, indicating successful download
        mock_client.assert_called_once_with('https://arxiv.org/pdf/1234.56789')  # Ensure the correct URL was called
        mock_open.assert_called_once()  # Ensure the PDF was opened for writing
        mock_rename.assert_called_once()  # Ensure renaming logic was called

    @patch('aiohttp.ClientSession')
    async def test_download_pdf_existing_file(self, mock_client):
        downloader = ArxivDownloader()

        # Simulate file already exists
        with patch('aiofiles.os.path.exists', return_value=True):
            result = await downloader.download_pdf('1234.56789')
            self.assertFalse(result)  # Should return False when file exists

if __name__ == "__main__":
    unittest.main()
