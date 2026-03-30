import unittest
from unittest.mock import patch, AsyncMock, MagicMock, call
from magi.repos.ssrn import Ssrn


class TestSsrnDownloader(unittest.IsolatedAsyncioTestCase):

    @patch('magi.repos.ssrn.async_playwright')
    async def test_download_registers_download_handler(self, mock_playwright_fn):
        """Verify that page.on('download', <callable>) is registered correctly."""
        ssrn = Ssrn(download_path='/tmp/test_downloads')

        # Build the mock chain: async_playwright().start() -> playwright
        mock_pw = AsyncMock()
        mock_playwright_fn.return_value.start = AsyncMock(return_value=mock_pw)

        # playwright.chromium.launch() -> browser
        mock_browser = AsyncMock()
        mock_pw.chromium.launch = AsyncMock(return_value=mock_browser)

        # browser.new_context() -> context
        mock_context = AsyncMock()
        mock_browser.new_context = AsyncMock(return_value=mock_context)

        # context.new_page() -> page
        mock_page = AsyncMock()
        mock_context.new_page = AsyncMock(return_value=mock_page)

        # page.goto() -> response (simulate failure to keep test short)
        mock_response = MagicMock()
        mock_response.ok = False
        mock_response.status = 500
        mock_page.goto = AsyncMock(return_value=mock_response)

        # Initialize playwright so the mock browser is injected
        ssrn.playwright = mock_pw
        ssrn.browser = mock_browser

        result = await ssrn._download('https://ssrn.com/abstract=1234')

        self.assertFalse(result)
        # Verify page.on was called with 'download' and a callable (the handler)
        mock_page.on.assert_called_once()
        on_args = mock_page.on.call_args[0]
        self.assertEqual(on_args[0], 'download')
        self.assertTrue(callable(on_args[1]))


if __name__ == "__main__":
    unittest.main()
