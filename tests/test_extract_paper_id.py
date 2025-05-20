import unittest

from pdf_downloader import extract_paper_id

class TestExtractPaperId(unittest.TestCase):

    def test_valid_paper_id_no_version(self):
        """Test when the URL is a valid ArXiv link with no version."""
        pdf_url = "https://arxiv.org/pdf/2205.11548.pdf"
        result = extract_paper_id(pdf_url)
        self.assertEqual(result, "2205.11548")

    def test_valid_paper_id_with_version(self):
        """Test when the URL is a valid ArXiv link with a version."""
        pdf_url = "https://arxiv.org/pdf/2205.11548v2.pdf"
        result = extract_paper_id(pdf_url)
        self.assertEqual(result, "2205.11548v2")

    def test_no_pdf_extension(self):
        """Test when the URL has no .pdf extension at the end."""
        pdf_url = "https://arxiv.org/pdf/2205.11548"
        result = extract_paper_id(pdf_url)
        self.assertEqual(result, "2205.11548")

    def test_invalid_url(self):
        """Test when the URL is not in the expected ArXiv PDF format."""
        pdf_url = "https://example.com/some/other/link"
        result = extract_paper_id(pdf_url)
        self.assertIsNone(result)

    def test_empty_url(self):
        """Test when the URL is empty."""
        pdf_url = ""
        result = extract_paper_id(pdf_url)
        self.assertIsNone(result)

    def test_url_with_trailing_slash(self):
        """Test when the URL has a trailing slash at the end."""
        pdf_url = "https://arxiv.org/pdf/2205.11548v3.pdf/"
        result = extract_paper_id(pdf_url)
        self.assertEqual(result, "2205.11548v3")

    def test_version_only_in_url(self):
        """Test when the URL has only a version (e.g., no paper ID)."""
        pdf_url = "https://arxiv.org/pdf/v2.pdf"
        result = extract_paper_id(pdf_url)
        self.assertIsNone(result)

    def test_additional_invalid_cases(self):
        """Additional tests for edge cases."""
        # URL with incorrect domain
        pdf_url = "http://arxiv.org/pdf/2205.11548.pdf"
        result = extract_paper_id(pdf_url)
        self.assertIsNone(result)
        
        # URL with multiple slashes
        pdf_url = "https://arxiv.org/pdf//2205.11548.pdf"
        result = extract_paper_id(pdf_url)
        self.assertIsNone(result)
        
        # URL with query parameters
        pdf_url = "https://arxiv.org/pdf/2205.11548v1.pdf?download=true"
        result = extract_paper_id(pdf_url)
        self.assertIsNone(result)
        
        # URL with uppercase letters
        pdf_url = "https://arxiv.org/PDF/2205.11548V1.PDF"
        result = extract_paper_id(pdf_url)
        self.assertIsNone(result)
        
        # URL with invalid paper ID format (missing digits before dot)
        pdf_url = "https://arxiv.org/pdf/22.11548.pdf"
        result = extract_paper_id(pdf_url)
        self.assertIsNone(result)
        
        # URL with too many digits in version suffix
        pdf_url = "https://arxiv.org/pdf/2205.11548v123.pdf"
        result = extract_paper_id(pdf_url)
        self.assertEqual(result, "2205.11548v123")  # Assuming versions can have multiple digits

    def test_additional_valid_cases(self):
        """Additional tests for valid cases."""
        # URL without version and trailing slash
        pdf_url = "https://arxiv.org/pdf/2101.00001"
        result = extract_paper_id(pdf_url)
        self.assertEqual(result, "2101.00001")
        
        # URL with version and no trailing slash
        pdf_url = "https://arxiv.org/pdf/2101.00001v3.pdf"
        result = extract_paper_id(pdf_url)
        self.assertEqual(result, "2101.00001v3")
        
        # URL with version and trailing slash
        pdf_url = "https://arxiv.org/pdf/2101.00001v4.pdf/"
        result = extract_paper_id(pdf_url)
        self.assertEqual(result, "2101.00001v4")

if __name__ == '__main__':
    unittest.main()