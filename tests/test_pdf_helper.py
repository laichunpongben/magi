# tests/test_pdf_helper.py

import os
import asyncio

import pytest

from magi.utils.pdf_helper import extract_text_from_pdf

# Directory containing test PDFs
TEST_DATA_DIR = os.path.join(os.path.dirname(__file__), 'data')

# Valid test PDF filenames
VALID_PDF_FILES = [
    'ssrn-4963618.pdf',
    '1412.5335.pdf',
    'ssrn-1969392.pdf',
    '2204.03341.pdf',
    '1612.00215.pdf',
    '2012.11696.pdf',
]

@pytest.fixture(scope='module')
def pdf_data():
    """
    Fixture to load PDF data for all valid test files.
    """
    data = {}
    for filename in VALID_PDF_FILES:
        pdf_path = os.path.join(TEST_DATA_DIR, filename)
        if not os.path.exists(pdf_path):
            pytest.fail(f"Test PDF file not found at path: {pdf_path}")
        with open(pdf_path, 'rb') as f:
            data[filename] = f.read()
    return data

@pytest.fixture
def invalid_pdf_bytes():
    """
    Fixture providing invalid PDF bytes.
    """
    return b'%PDF-1.4 invalid content without proper structure'

@pytest.fixture
def empty_pdf_bytes():
    """
    Fixture providing empty PDF bytes.
    """
    return b''

@pytest.mark.asyncio
class TestExtractTextSuccess:
    @pytest.mark.parametrize("filename", VALID_PDF_FILES)
    async def test_valid_pdfs(self, pdf_data, filename):
        """
        Test that text is successfully extracted from valid PDFs.
        """
        pdf_bytes = pdf_data[filename]
        text = await extract_text_from_pdf(pdf_bytes)  # Use await to call async function
        assert text is not None, f"The extracted text for {filename} should not be None."
        assert isinstance(text, str), f"The extracted text for {filename} should be a string."
        assert len(text) > 0, f"The extracted text for {filename} should not be empty."

@pytest.mark.asyncio
class TestExtractTextEdgeCases:
    async def test_invalid_pdf(self, invalid_pdf_bytes):
        """
        Test that extraction returns None for invalid PDF bytes.
        """
        text = await extract_text_from_pdf(invalid_pdf_bytes)  # Use await to call async function
        assert text is None, "Extraction should return None for invalid PDF bytes."

    async def test_empty_pdf(self, empty_pdf_bytes):
        """
        Test that extraction returns None for empty PDF bytes.
        """
        text = await extract_text_from_pdf(empty_pdf_bytes)  # Use await to call async function
        assert text is None, "Extraction should return None for empty PDF bytes."