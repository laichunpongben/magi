# indexer.py

import os
import asyncio
import logging
from concurrent.futures import TimeoutError

from phi.vectordb.pgvector import PgVector

from knowledge_base import KnowledgeBase
from utils.llm_helper import get_embedder
from utils.logging_helper import logger
from config import POSTGRES_CONNECTION

# Path to your "data" folder where PDFs are stored
DATA_FOLDER = './data'

async def process_file(kb_local, file_info, timeout, semaphore):
    """
    Process a single file asynchronously with a timeout.

    Args:
        kb_local (KnowledgeBase): Local KnowledgeBase instance.
        file_info (dict): Information about the file to process.
        timeout (int): Timeout in seconds for processing each task.
        semaphore (asyncio.Semaphore): Semaphore to limit concurrency.
    """
    async with semaphore:  # Ensure that no more than 4 tasks are processed concurrently
        try:
            # Use asyncio to handle the file processing with timeout
            await asyncio.wait_for(kb_local.handle_pdf_file(file_info), timeout=timeout)
            logger.debug(f"Successfully indexed PDF file: {file_info['file_name']}")
        except asyncio.TimeoutError:
            logger.error(f"Processing of {file_info['file_name']} timed out.")
        except Exception as e:
            logger.error(f"Error processing file {file_info['file_name']}: {e}")

async def index_pdfs_from_folder(kb: KnowledgeBase, pdf_files):
    """
    Index PDFs from the folder asynchronously, with a semaphore to control concurrency.

    Args:
        kb (KnowledgeBase): KnowledgeBase instance.
        pdf_files (list): List of file info dictionaries.
    """
    # Initialize the semaphore to limit concurrency to 4 tasks at a time
    semaphore = asyncio.Semaphore(4)

    if not pdf_files:
        logger.info("No PDF files found in the data folder.")
        return

    # Process each file asynchronously
    tasks = []
    timeout = 600  # Timeout for each task
    for file_info in pdf_files:
        tasks.append(process_file(kb, file_info, timeout, semaphore))

    # Await all tasks concurrently
    await asyncio.gather(*tasks)

async def index_pdfs():
    # Initialize the KnowledgeBase (no need to pass it to the worker)
    vector_db = PgVector(
        table_name="documents",
        db_url=POSTGRES_CONNECTION,
        embedder=get_embedder(),
    )
    knowledge_base = KnowledgeBase(sources=[], vector_db=vector_db)

    # Get all PDF files from the data folder
    pdf_files = [f for f in os.listdir(DATA_FOLDER) if f.endswith('.pdf')]
    
    # Convert relative path to absolute path and create file_info dictionary
    file_info_list = []
    for pdf_file in pdf_files:
        pdf_path = os.path.abspath(os.path.join(DATA_FOLDER, pdf_file))
        file_info = {
            "file_url": pdf_path,  # Use absolute file path
            "file_name": pdf_file,
            "mime_type": "application/pdf"
        }
        file_info_list.append(file_info)

    # Process files in parallel using asyncio, with concurrency controlled by the semaphore
    await index_pdfs_from_folder(knowledge_base, file_info_list)

# Main entry point function
def index_pdfs_sync():
    asyncio.run(index_pdfs())

# Entry point check
if __name__ == "__main__":
    from dotenv import load_dotenv
    load_dotenv()
    index_pdfs_sync()