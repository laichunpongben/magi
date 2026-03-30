# runner_repository.py

import asyncio
import sys

from reference_service import (
    load_unverified_references,
    load_references_needing_download,
    save_or_update_reference
)
from repos.arxiv import Arxiv
from repos.ssrn import Ssrn

from utils.logging_helper import logger

# --------------------------------------------------------------------------
# HELPER TASKS
# --------------------------------------------------------------------------

async def verify_reference(reference, repository):
    """
    Verify a single reference's title using the repository's verify_title method.
    Update the DB with results.
    """
    # If it's already verified or mismatch, skip
    if reference.verified:
        logger.debug(f"Skipping verify; already verified: {reference.title}")
        return reference
    
    logger.debug(f"Verifying reference: {reference.title}")
    ok = await repository.verify_title(reference.url, reference.title)
    if ok:
        reference.verified = True
        reference.status = "title verified"
    elif ok is None:
        reference.verified = None
        reference.status = "unexpected error"
    else:
        reference.verified = False
        reference.status = "title mismatch"
    logger.debug(f"VERIFIED: {reference.verified}")
    await save_or_update_reference(reference)
    return reference


async def download_reference(reference, repository):
    """
    Download a single reference if verified. Update the DB with results.
    """
    # If not verified, skip
    if not reference.verified:
        logger.debug(f"Skipping download; not verified: {reference.title}")
        return reference

    # If already saved or mismatch, skip
    if reference.downloaded:
        logger.debug(f"Skipping download; already downloaded: {reference.title}")
        return reference

    logger.debug(f"Downloading reference: {reference.title}")
    success = await repository.download_pdf(reference)
    if success:
        reference.downloaded = True
        reference.status = "pdf saved"
    else:
        reference.downloaded = False
        reference.status = "pdf download failed"

    logger.debug(f"DOWNLOADED: {reference.downloaded}")
    await save_or_update_reference(reference)
    return reference


# --------------------------------------------------------------------------
# CONCURRENT RUNNERS
# --------------------------------------------------------------------------

async def run_verifier(repository_name: str, max_concurrent_tasks: int = 4):
    """
    Verify references for the given repository concurrently. 
    """
    # Select the repository class
    if repository_name == "arxiv":
        repository_cls = Arxiv
    elif repository_name == "ssrn":
        repository_cls = Ssrn
    else:
        logger.error(f"Unsupported repository: {repository_name}")
        return

    async with repository_cls() as repository:
        logger.debug(f"Starting verification for {repository_name} with concurrency={max_concurrent_tasks}")
        semaphore = asyncio.Semaphore(max_concurrent_tasks)

        last_id = None
        limit = 100

        # Loop through the DB results in batches
        while True:
            refs = await load_unverified_references(repository_name, limit, last_id=last_id)
            if not refs:
                break

            try:
                async with asyncio.TaskGroup() as tg:
                    for r in refs:
                        tg.create_task(_verify_with_semaphore(r, repository, semaphore))
            except Exception as e:
                logger.error(f"Error verifying references batch: {e}")
                continue

            last_id = refs[-1].id

        logger.debug(f"Completed verification for repository={repository_name}")

async def _verify_with_semaphore(reference, repository, semaphore):
    async with semaphore:
        return await verify_reference(reference, repository)


async def run_downloader(repository_name: str, max_concurrent_tasks: int = 4):
    """
    Download references for the given repository concurrently.
    """
    # Select the repository class
    if repository_name == "arxiv":
        repository_cls = Arxiv
    elif repository_name == "ssrn":
        repository_cls = Ssrn
    else:
        logger.error(f"Unsupported repository: {repository_name}")
        return

    async with repository_cls() as repository:
        logger.debug(f"Starting PDF downloads for {repository_name} with concurrency={max_concurrent_tasks}")
        semaphore = asyncio.Semaphore(max_concurrent_tasks)

        last_id = None
        limit = 100

        while True:
            refs = await load_references_needing_download(repository_name, limit, last_id=last_id)
            if not refs:
                break

            try:
                async with asyncio.TaskGroup() as tg:
                    for r in refs:
                        tg.create_task(_download_with_semaphore(r, repository, semaphore))
            except Exception as e:
                logger.error(f"Error downloading references batch: {e}")
                continue

            last_id = refs[-1].id

        logger.debug(f"Completed PDF downloads for repository={repository_name}")

async def _download_with_semaphore(reference, repository, semaphore):
    async with semaphore:
        return await download_reference(reference, repository)

# --------------------------------------------------------------------------
# SEQUENTIAL RUNNERS
# --------------------------------------------------------------------------

async def run_verifier_sequential(repository_name: str, delay_between_tasks: float = 1):
    """
    Verify references sequentially, with an optional delay between each verification.
    """
    if repository_name == "arxiv":
        repository_cls = Arxiv
    elif repository_name == "ssrn":
        repository_cls = Ssrn
    else:
        logger.error(f"Unsupported repository: {repository_name}")
        return

    async with repository_cls() as repository:
        logger.debug(f"Starting sequential verification for {repository_name}, delay={delay_between_tasks}")

        last_id = None
        limit = 100

        while True:
            refs = await load_unverified_references(repository_name, limit, last_id=last_id)
            if not refs:
                break

            for r in refs:
                try:
                    await verify_reference(r, repository)
                except Exception as e:
                    logger.error(f"Error verifying reference '{r.title}': {e}")
                await asyncio.sleep(delay_between_tasks)

            last_id = refs[-1].id

        logger.debug(f"Completed sequential verification for {repository_name}")


async def run_downloader_sequential(repository_name: str, delay_between_tasks: float = 1):
    """
    Download references sequentially, with an optional delay between each download.
    """
    if repository_name == "arxiv":
        repository_cls = Arxiv
    elif repository_name == "ssrn":
        repository_cls = Ssrn
    else:
        logger.error(f"Unsupported repository: {repository_name}")
        return

    async with repository_cls() as repository:
        logger.debug(f"Starting sequential downloads for {repository_name}, delay={delay_between_tasks}")

        last_id = None
        limit = 100

        while True:
            refs = await load_references_needing_download(repository_name, limit, last_id=last_id)
            if not refs:
                break

            for r in refs:
                try:
                    await download_reference(r, repository)
                except Exception as e:
                    logger.error(f"Error downloading reference '{r.title}': {e}")
                await asyncio.sleep(delay_between_tasks)

            last_id = refs[-1].id

        logger.debug(f"Completed sequential downloads for {repository_name}")

# --------------------------------------------------------------------------
# MAIN CLI
# --------------------------------------------------------------------------

if __name__ == "__main__":
    """
    Example usage:
      python runner_repository.py arxiv verify --mode concurrent
      python runner_repository.py arxiv download --mode sequential --delay 2

    (You can adjust argument parsing to match your preferences.)
    """
    if len(sys.argv) < 3:
        logger.error("Usage: python runner_repository.py <repository> <verify|download> [--mode concurrent|sequential] [--delay <seconds>]")
        sys.exit(1)

    repository_arg = sys.argv[1].lower()
    action_arg = sys.argv[2].lower()

    # Default mode is concurrent
    mode = 'concurrent'
    delay = 1.0

    # Parse extra CLI args
    i = 3
    while i < len(sys.argv):
        arg = sys.argv[i]
        if arg == '--mode' and i+1 < len(sys.argv):
            mode = sys.argv[i+1].lower()
            i += 2
        elif arg == '--delay' and i+1 < len(sys.argv):
            try:
                delay = float(sys.argv[i+1])
                i += 2
            except ValueError:
                logger.error("Invalid delay value. Must be a number of seconds.")
                sys.exit(1)
        else:
            logger.error(f"Unknown argument: {arg}")
            sys.exit(1)

    # Decide which function to call based on arguments
    if action_arg == 'verify':
        if mode == 'concurrent':
            asyncio.run(run_verifier(repository_arg))
        elif mode == 'sequential':
            asyncio.run(run_verifier_sequential(repository_arg, delay_between_tasks=delay))
        else:
            logger.error("Invalid mode. Use 'concurrent' or 'sequential' for verify.")
    elif action_arg == 'download':
        if mode == 'concurrent':
            asyncio.run(run_downloader(repository_arg))
        elif mode == 'sequential':
            asyncio.run(run_downloader_sequential(repository_arg, delay_between_tasks=delay))
        else:
            logger.error("Invalid mode. Use 'concurrent' or 'sequential' for download.")
    else:
        logger.error("Invalid action. Use 'verify' or 'download'.")
        sys.exit(1)
