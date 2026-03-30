import unittest
from unittest.mock import patch, AsyncMock, MagicMock
from magi.repos.arxiv import Arxiv


class TestArxivDownloader(unittest.IsolatedAsyncioTestCase):

    @patch('aiofiles.os.path.exists', new_callable=AsyncMock, return_value=False)
    @patch('aiofiles.open')
    async def test_download_pdf(self, mock_open, mock_exists):
        arxiv = Arxiv(download_path='/tmp/test_downloads')

        # Mock the aiohttp session and response
        mock_response = AsyncMock()
        mock_response.status = 200
        mock_response.read = AsyncMock(return_value=b"PDF data")
        mock_response.__aenter__ = AsyncMock(return_value=mock_response)
        mock_response.__aexit__ = AsyncMock(return_value=False)

        mock_session = AsyncMock()
        mock_session.get = MagicMock(return_value=mock_response)
        mock_session.close = AsyncMock()

        # Mock the file write context manager
        mock_file = AsyncMock()
        mock_open.return_value.__aenter__ = AsyncMock(return_value=mock_file)
        mock_open.return_value.__aexit__ = AsyncMock(return_value=False)

        # Inject the mock session directly
        arxiv.session = mock_session

        result = await arxiv._download('https://arxiv.org/pdf/1234.56789')

        self.assertTrue(result)
        mock_session.get.assert_called_once()
        # Verify the URL passed to session.get contains the paper ID
        call_args = mock_session.get.call_args
        self.assertIn('1234.56789', call_args[0][0])
        mock_open.assert_called_once()

    @patch('aiofiles.os.path.exists', new_callable=AsyncMock, return_value=True)
    async def test_check_duplicate_existing_file(self, mock_exists):
        arxiv = Arxiv(download_path='/tmp/test_downloads')

        result = await arxiv.check_duplicate('1234.56789')
        self.assertTrue(result)


if __name__ == "__main__":
    unittest.main()
