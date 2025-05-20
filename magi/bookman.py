# bookman.py

import asyncio
import json
from datetime import datetime, timezone
from pathlib import Path

from sqlalchemy.ext.asyncio import AsyncSession, create_async_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy import func
from sqlalchemy.future import select
from sqlalchemy import func, case
import aiofiles

from models import Reference
from utils.logging_helper import logger
from config import POSTGRES_CONNECTION

# Create an async engine
engine = create_async_engine(POSTGRES_CONNECTION, echo=False)

# Create a sessionmaker factory
SessionLocal = sessionmaker(
    bind=engine,
    class_=AsyncSession,
    expire_on_commit=False,
)

async def get_counts(session: AsyncSession):
    """
    Retrieves the counts of verified, not verified, downloaded, and indexed references.
    
    Args:
        session (AsyncSession): The SQLAlchemy asynchronous session.
    
    Returns:
        dict: A dictionary containing the counts.
    """
    logger.debug("Fetching counts from the database.")

    stmt = select(
        func.count(Reference.id).label("total_references"),
        func.sum(
            case(
                (Reference.verified == True, 1),
                else_=0
            )
        ).label("verified"),
        func.sum(
            case(
                (Reference.verified == False, 1),
                else_=0
            )
        ).label("verified_false"),
        func.sum(
            case(
                (Reference.downloaded == True, 1),
                else_=0
            )
        ).label("downloaded"),
        func.sum(
            case(
                (Reference.indexed == True, 1),
                else_=0
            )
        ).label("indexed"),
    ).select_from(Reference)

    try:
        result = await session.execute(stmt)
        counts = result.fetchone()

        if counts:
            logger.debug(f"Counts fetched: {counts}")
            return {
                "timestamp": datetime.now(timezone.utc).isoformat(),
                "total_references": counts.total_references or 0,
                "verified": counts.verified or 0,
                "verified_false": counts.verified_false or 0,
                "downloaded": counts.downloaded or 0,
                "indexed": counts.indexed or 0,
            }
        else:
            logger.warning("No counts retrieved; returning zeros.")
            return {
                "timestamp": datetime.now(timezone.utc).isoformat(),
                "total_references": 0,
                "verified": 0,
                "verified_false": 0,
                "downloaded": 0,
                "indexed": 0,
            }
    except Exception as e:
        logger.error(f"An error occurred while fetching counts: {e}")
        # Depending on your application's needs, you might want to re-raise the exception
        # or return a default value. Here, we'll return zeros.
        return {
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "total_references": 0,
            "verified": 0,
            "verified_false": 0,
            "downloaded": 0,
            "indexed": 0,
        }

async def save_snapshot(snapshot: dict, filename: str = "output/snapshots.json"):
    """
    Saves the snapshot dictionary to a JSON file as part of a JSON list.
    If the file does not exist, it creates a new list. Otherwise, it appends
    the snapshot to the existing list.

    Args:
        snapshot (dict): The snapshot data to save.
        filename (str): The name of the file to save the snapshot to.
    """
    file_path = Path(filename)
    try:
        # Ensure the output directory exists
        file_path.parent.mkdir(parents=True, exist_ok=True)

        snapshots = []
        
        if file_path.exists():
            # Asynchronously read existing snapshots
            async with aiofiles.open(file_path, "r", encoding="utf-8") as f:
                try:
                    content = await f.read()
                    snapshots = json.loads(content)
                    if not isinstance(snapshots, list):
                        logger.error(f"Error: {filename} does not contain a JSON list.")
                        snapshots = []
                except json.JSONDecodeError:
                    logger.error(f"Error: {filename} contains invalid JSON. Starting a new list.")
                    snapshots = []
        
        # Append the new snapshot
        snapshots.append(snapshot)

        # Trim to the last 1500 snapshots
        snapshots = snapshots[-1500:]

        # Asynchronously write back to the file
        async with aiofiles.open(file_path, "w", encoding="utf-8") as f:
            await f.write(json.dumps(snapshots, indent=4))
        
        logger.info(f"Snapshot appended to {filename}")
    
    except Exception as e:
        logger.error(f"Error saving snapshot: {e}")

async def monitor():
    """
    The main asynchronous function to create a session, retrieve counts,
    and save the snapshot.
    """
    async with SessionLocal() as session:
        try:
            counts = await get_counts(session)
            await save_snapshot(counts)
        except Exception as e:
            logger.error(f"An error occurred: {e}")

if __name__ == "__main__":
    asyncio.run(monitor())
