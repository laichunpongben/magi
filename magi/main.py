# main.py

import asyncio
import logging
import sys
import signal
from dataclasses import dataclass, field
from typing import Callable, Any, List, Optional

from dotenv import load_dotenv

from retriever import retrieve
from runner_repository import (
    run_downloader,
    run_downloader_sequential,
    run_verifier,
    run_verifier_sequential,
)
from indexer import index_pdfs
from editor import (
    edit_refs_verified_false,
    edit_refs_empty_url,
)
from summarizer import summarize_pdfs
from bookman import monitor
from models import init_db
from utils.logging_helper import logger

# Load environment variables
load_dotenv()

# Initialize database engine and create tables
init_db()

@dataclass
class TaskConfig:
    name: str
    coro: Callable[..., Any]
    coro_args: Optional[List[Any]] = field(default_factory=list)
    coro_kwargs: Optional[dict] = field(default_factory=dict)
    max_attempts: int = 3
    delay_between_attempts: int = 5
    sleep_after_success: int = 10  # Default sleep time after successful execution

async def generic_task_runner(
    name: str,
    coro: Callable[..., Any],
    stop_event: asyncio.Event,
    max_attempts: int = 3,
    delay_between_attempts: int = 5,
    sleep_after_success: int = 10,
    coro_args: Optional[List[Any]] = None,
    coro_kwargs: Optional[dict] = None,
):
    attempt_count = 0
    coro_args = coro_args or []
    coro_kwargs = coro_kwargs or {}
    try:
        while not stop_event.is_set():
            try:
                logger.info(f"Starting {name} process...")
                await coro(*coro_args, **coro_kwargs)
                logger.info(f"Successfully completed {name} process.")
                attempt_count = 0  # Reset after successful run
            except Exception as e:
                logger.error(f"Error in {name} process: {e}")
                attempt_count += 1
                if attempt_count >= max_attempts:
                    logger.error(f"Max attempts reached for {name}. Stopping this task.")
                    break
                else:
                    logger.info(
                        f"Retrying {name} in {delay_between_attempts} seconds... "
                        f"(Attempt {attempt_count}/{max_attempts})"
                    )
                    await asyncio.sleep(delay_between_attempts)
                    continue  # Retry immediately after delay
            await asyncio.sleep(sleep_after_success)  # Yield control
    except asyncio.CancelledError:
        logger.info(f"{name} task received cancellation.")
        # Perform any necessary cleanup here
        raise

def setup_signal_handler(stop_event: asyncio.Event):
    """Setup signal handlers to allow graceful termination of all tasks."""
    shutdown_initiated = False  # Flag to prevent multiple shutdowns

    def signal_handler():
        nonlocal shutdown_initiated
        if not shutdown_initiated:
            logger.info("Gracefully shutting down...")
            stop_event.set()
            shutdown_initiated = True
        else:
            logger.info("Shutdown already in progress...")

    loop = asyncio.get_running_loop()
    for sig in (signal.SIGINT, signal.SIGTERM):
        try:
            loop.add_signal_handler(sig, signal_handler)
        except NotImplementedError:
            # Signal handlers are not implemented on some platforms (e.g., Windows)
            signal.signal(sig, lambda s, f: signal_handler())

async def main():
    # Create a stop event that can be triggered by signal handlers
    stop_event = asyncio.Event()
    setup_signal_handler(stop_event)

    # Define all tasks in a list
    tasks_config = [
        TaskConfig(
            name="retrieval",
            coro=retrieve,
            sleep_after_success=1
        ),
        TaskConfig(
            name="arxiv_pdf_verification",
            coro=run_verifier_sequential,
            coro_args=['arxiv'],
            coro_kwargs={'delay_between_tasks': 0.25},
            sleep_after_success=10
        ),
        TaskConfig(
            name="arxiv_pdf_download",
            coro=run_downloader_sequential,
            coro_args=['arxiv'],
            coro_kwargs={'delay_between_tasks': 1},
            sleep_after_success=30
        ),
        TaskConfig(
            name="ssrn_pdf_verification",
            coro=run_verifier_sequential,
            coro_args=['ssrn'],
            coro_kwargs={'delay_between_tasks': 10},
            sleep_after_success=10
        ),
        TaskConfig(
            name="ssrn_pdf_download",
            coro=run_downloader_sequential,
            coro_args=['ssrn'],
            coro_kwargs={'delay_between_tasks': 10},
            sleep_after_success=30
        ),
        TaskConfig(
            name="indexing",
            coro=index_pdfs,
            sleep_after_success=10
        ),
        TaskConfig(
            name="verified_false_editing",
            coro=edit_refs_verified_false,
            sleep_after_success=1
        ),
        TaskConfig(
            name="empty_url_editing",
            coro=edit_refs_empty_url,
            sleep_after_success=1
        ),
        TaskConfig(
            name="summarization",
            coro=summarize_pdfs,
            sleep_after_success=10
        ),
        TaskConfig(
            name="monitoring",
            coro=monitor,
            sleep_after_success=60
        ),
    ]

    # Create tasks based on the configuration
    tasks = [
        asyncio.create_task(
            generic_task_runner(
                name=cfg.name,
                coro=cfg.coro,
                stop_event=stop_event,
                max_attempts=cfg.max_attempts,
                delay_between_attempts=cfg.delay_between_attempts,
                sleep_after_success=cfg.sleep_after_success,
                coro_args=cfg.coro_args,
                coro_kwargs=cfg.coro_kwargs
            )
        )
        for cfg in tasks_config
    ]

    # Wait until all tasks are completed or stop_event is set
    try:
        await stop_event.wait()
    except asyncio.CancelledError:
        pass
    finally:
        logger.info("Cancellation initiated. Waiting for tasks to finish...")
        for task in tasks:
            task.cancel()
        await asyncio.gather(*tasks, return_exceptions=True)
        logger.info("All tasks have been cancelled.")

if __name__ == "__main__":
    try:
        asyncio.run(main())
    except Exception as e:
        logger.error(f"Unexpected error: {e}")
        sys.exit(1)
