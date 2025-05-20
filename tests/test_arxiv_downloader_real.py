import unittest
import os

from arxiv_downloader import ArxivDownloader

class TestArxivDownloaderReal(unittest.IsolatedAsyncioTestCase):

    def setUp(self):
        # Set up the downloader instance
        self.downloader = ArxivDownloader(download_path="./downloads")
        self.id = "1605.05396"

    async def test_download_pdf_real_case(self):
        paper_id = self.id  # Replace with a real Arxiv paper ID
        pdf_path = os.path.join(self.downloader.download_path, f"{paper_id}.pdf")

        # Ensure that the file does not already exist before testing
        if os.path.exists(pdf_path):
            os.remove(pdf_path)

        # Download the PDF (Real test case)
        result = await self.downloader.download_pdf(paper_id)
        self.assertTrue(result)  # The result should be True if download was successful

        # Check if the PDF file was saved
        self.assertTrue(os.path.exists(pdf_path), f"PDF not found at {pdf_path}")

        # Check if the file is not empty (you can also check its size)
        self.assertGreater(os.path.getsize(pdf_path), 0, "Downloaded PDF is empty")

        # Optionally, you could check the content type by inspecting the file (e.g., open it, check for PDF header)

    def tearDown(self):
        # Clean up (remove downloaded PDF after test)
        pdf_path = os.path.join(self.downloader.download_path, f"{self.id}.pdf")
        if os.path.exists(pdf_path):
            os.remove(pdf_path)

if __name__ == "__main__":
    unittest.main()
