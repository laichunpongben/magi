# indexer.py

import os
import asyncio
import logging
import multiprocessing
import time
from concurrent.futures import TimeoutError

from phi.vectordb.pgvector import PgVector

from knowledge_base import KnowledgeBase
from utils.llm_helper import get_embedder
from utils.logging_helper import logger
from config import POSTGRES_CONNECTION

# Path to your "data" folder where PDFs are stored
DATA_FOLDER = './data'

# Use a scoped spawn context instead of globally overriding the start method
mp_context = multiprocessing.get_context('spawn')

def worker(task_queue, db_url, current_files, worker_id, timeout=600):
    """
    Process files from the task queue.

    Args:
        task_queue (Queue): Queue to pull tasks from.
        db_url (str): Database connection URL.
        current_files (dict): Shared dictionary to track current file per worker.
        worker_id (int): Unique identifier for the worker.
        timeout (int): Timeout in seconds for processing each task.
    """
    # Initialize embedder inside the worker process to avoid pickling issues
    embedder = get_embedder()

    # Initialize PgVector and KnowledgeBase in the worker process
    vector_db = PgVector(
        table_name="documents",
        db_url=db_url,
        embedder=embedder,
    )
    kb_local = KnowledgeBase(sources=[], vector_db=vector_db)
    
    while True:
        # Get a task (file info) from the queue
        file_info = task_queue.get()

        # If the task is None, it indicates worker termination
        if file_info is None:
            break

        # Update the shared dictionary with the current file
        current_files[worker_id] = file_info['file_name']

        # Log the file being processed
        logger.debug(f"Worker {worker_id} started processing file: {file_info['file_name']}")

        try:
            # Run the task with a timeout
            asyncio.run(process_with_timeout(kb_local, file_info, timeout))
            logger.debug(f"Successfully indexed PDF file: {file_info['file_name']}")
        except TimeoutError:
            # Log the timeout error with specific file name
            logger.error(f"Processing of {file_info['file_name']} timed out.")
        except Exception as e:
            # Log any other errors with specific file name
            logger.error(f"Error processing file {file_info['file_name']}: {e}")
        finally:
            # Remove the entry from the shared dictionary after processing
            current_files.pop(worker_id, None)

async def process_with_timeout(kb_local, file_info, timeout):
    """
    Handle processing with timeout using asyncio.

    Args:
        kb_local (KnowledgeBase): Local KnowledgeBase instance.
        file_info (dict): Information about the file to process.
        timeout (int): Timeout in seconds.

    Raises:
        TimeoutError: If processing exceeds the specified timeout.
    """
    async def process():
        await kb_local.handle_pdf_file(file_info)

    try:
        return await asyncio.wait_for(process(), timeout=timeout)
    except asyncio.TimeoutError:
        raise TimeoutError(f"Processing the file {file_info['file_name']} took too long and was cancelled.")

def process_files_in_parallel(pdf_files, db_url, num_workers=None):
    """
    Add tasks to the queue and spawn worker processes.

    Args:
        pdf_files (list): List of PDF file information dictionaries.
        db_url (str): Database connection URL.
        num_workers (int, optional): Number of worker processes. Defaults to 4.
    """
    if num_workers is None:
        num_workers = 4

    # Create a Manager for shared state
    with mp_context.Manager() as manager:
        # Shared dictionary to track current file per worker
        current_files = manager.dict()

        # Create a queue to hold tasks
        task_queue = mp_context.Queue()

        # Spawn the worker processes
        processes = []
        for worker_id in range(num_workers):
            p = mp_context.Process(
                target=worker,
                args=(task_queue, db_url, current_files, worker_id)
            )
            p.start()
            processes.append((p, worker_id))

        # Add tasks (PDF files) to the queue
        for file_info in pdf_files:
            task_queue.put(file_info)

        # Add `None` to the queue to signal worker processes to exit
        for _ in range(num_workers):
            task_queue.put(None)

        # Wait for processes to complete and check for crashes
        for p, worker_id in processes:
            p.join()

            if p.exitcode != 0:
                logger.error(
                    f"Worker {worker_id} (pid {p.pid}) exited with code {p.exitcode}"
                )

def log_current_files(current_files):
    """
    Optional: Periodically log the current files being processed by workers.
    
    Args:
        current_files (dict): Shared dictionary tracking current file per worker.
    """
    while True:
        for worker_id, file_name in current_files.items():
            logger.info(f"Worker {worker_id} is processing file: {file_name}")
        time.sleep(60)  # Adjust the interval as needed

# Function to index PDFs from the folder (this will be used in the entrypoint)
async def index_pdfs_from_folder(kb: KnowledgeBase):
    # Get all PDF files from the data folder
    pdf_files = [f for f in os.listdir(DATA_FOLDER) if f.endswith('.pdf')]
    
    if not pdf_files:
        logger.info("No PDF files found in the data folder.")
        return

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

    # Process files in parallel using the task queue, run in executor to avoid
    # blocking the event loop
    loop = asyncio.get_running_loop()
    await loop.run_in_executor(
        None, process_files_in_parallel, file_info_list, POSTGRES_CONNECTION
    )

async def index_pdfs():
    # Initialize the KnowledgeBase (no need to pass it to the worker)
    vector_db = PgVector(
        table_name="documents",
        db_url=POSTGRES_CONNECTION,
        embedder=get_embedder(),
    )
    knowledge_base = KnowledgeBase(sources=[], vector_db=vector_db)

    await index_pdfs_from_folder(knowledge_base)

# Main entry point function
def index_pdfs_sync():
    asyncio.run(index_pdfs())

# Entry point check
if __name__ == "__main__":
    from dotenv import load_dotenv
    load_dotenv()
    index_pdfs_sync()

