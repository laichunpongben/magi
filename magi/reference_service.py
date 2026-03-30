# reference_service.py

import logging
from typing import Optional

from sqlalchemy.ext.asyncio import AsyncSession, create_async_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.future import select

from models import Reference
from config import POSTGRES_CONNECTION
from utils.logging_helper import logger

sqlalchemy_logger = logging.getLogger('sqlalchemy.engine.Engine')
sqlalchemy_logger.disabled = True

engine = create_async_engine(POSTGRES_CONNECTION, echo=True)
SessionLocal = sessionmaker(bind=engine, class_=AsyncSession, expire_on_commit=False)

repository_filters = {
    'arxiv': Reference.url.contains('arxiv.org'),
    'ssrn': Reference.url.contains('ssrn.com'),
    # Add more repositories here as needed
}

async def load_unverified_references(repository: Optional[str] = None, limit: int = 100, offset: int = 0):
    """
    Loads references that haven't been verified yet (verified IS NULL).
    For arxiv: references with 'arxiv.org' in the url.
    If SSRN or others are needed, adapt similarly.
    """
    logger.debug(f"Loading unverified references for {repository} (limit={limit}, offset={offset})")
    async with SessionLocal() as session:
        if repository in list(repository_filters.keys()):
            stmt = (
                select(Reference)
                .filter(repository_filters.get(repository))
                .filter(Reference.verified.is_(None))
                .order_by(Reference.id.desc())
                .limit(limit)
                .offset(offset)
            )
        else:
            logger.warning(f"Unknown repository: {repository}")
            stmt = (
                select(Reference)
                .filter(Reference.verified.is_(None))
                .order_by(Reference.id.desc())
                .limit(limit)
                .offset(offset)
            )

        result = await session.execute(stmt)
        references = result.scalars().all()
        logger.debug(f"Loaded {len(references)} unverified references for {repository}.")
        return references


async def load_verified_false_references(repository: Optional[str] = None, limit: int = 100, offset: int = 0):
    """
    Loads references that are explicitly marked as unverified (verified=False).
    For arxiv: references with 'arxiv.org' in the url.
    If SSRN or others are needed, adapt similarly.
    """
    logger.debug(f"Loading unverified (verified=False) references for {repository} (limit={limit}, offset={offset})")
    async with SessionLocal() as session:
        if repository in list(repository_filters.keys()):
            stmt = (
                select(Reference)
                .filter(repository_filters.get(repository))
                .filter(Reference.verified == False)
                .order_by(Reference.id.desc())
                .limit(limit)
                .offset(offset)
            )
        else:
            logger.warning(f"Unknown repository: {repository}")
            stmt = (
                select(Reference)
                .filter(Reference.verified == False)
                .order_by(Reference.id.desc())
                .limit(limit)
                .offset(offset)
            )

        result = await session.execute(stmt)
        references = result.scalars().all()
        logger.debug(f"Loaded {len(references)} unverified (verified=False) references for {repository}.")
        return references


async def load_empty_url_references(repository: Optional[str] = None, limit: int = 100, offset: int = 0):
    """
    Loads references that have empty urls (url is NULL or url == '').
    """
    logger.debug(f"Loading unverified (verified=False) references for {repository} (limit={limit}, offset={offset})")
    async with SessionLocal() as session:
        if repository in list(repository_filters.keys()):
            stmt = (
                select(Reference)
                .filter(repository_filters.get(repository))
                .filter((Reference.url == '') | (Reference.url.is_(None)))
                .order_by(Reference.id.desc())
                .limit(limit)
                .offset(offset)
            )
        else:
            logger.warning(f"Unknown repository: {repository}")
            stmt = (
                select(Reference)
                .filter((Reference.url == '') | (Reference.url.is_(None)))
                .order_by(Reference.id.desc())
                .limit(limit)
                .offset(offset)
            )

        result = await session.execute(stmt)
        references = result.scalars().all()
        logger.debug(f"Loaded {len(references)} empty url references for {repository}.")
        return references


async def load_references_needing_download(repository: str, limit: int = 100, offset: int = 0):
    """
    Loads references that are verified (verified=True) but do not have a final 'pdf saved' or 'pdf already saved' status.
    """
    logger.debug(f"Loading references needing download for {repository} (limit={limit}, offset={offset})")
    async with SessionLocal() as session:
        if repository in list(repository_filters.keys()):
            stmt = (
                select(Reference)
                .filter(repository_filters.get(repository))
                .filter(Reference.verified == True)
                .filter((Reference.downloaded == False) | (Reference.downloaded.is_(None)))
                .order_by(Reference.id.desc())
                .limit(limit)
                .offset(offset)
            )
        else:
            logger.warning(f"Unknown repository: {repository}")
            stmt = (
                select(Reference)
                .filter(Reference.verified == True)
                .filter((Reference.downloaded == False) | (Reference.downloaded.is_(None)))
                .order_by(Reference.id.desc())
                .limit(limit)
                .offset(offset)
            )

        result = await session.execute(stmt)
        references = result.scalars().all()
        logger.debug(f"Loaded {len(references)} references needing download for {repository}.")
        return references


async def save_or_update_reference(reference: Reference):
    """Save or update the reference in the DB by matching certain fields."""
    async with SessionLocal() as session:
        if reference.id is not None:
            query = select(Reference).filter(Reference.id == reference.id)
        else:
            query = select(Reference).filter(
                Reference.title == reference.title,
                Reference.authors == reference.authors,
                Reference.year == reference.year,
                Reference.citation == reference.citation,
                Reference.url == reference.url,
            )
        result = await session.execute(query)
        existing = result.scalar()

        if existing:
            existing.status = reference.status
            existing.verified = reference.verified
            existing.downloaded = reference.downloaded
            existing.indexed = reference.indexed
            logger.debug(
                f"Updated: {reference.title} -> status={reference.status}, verified={reference.verified}, downloaded={reference.downloaded}, indexed={reference.indexed}"
            )
        else:
            session.add(reference)
            logger.debug(f"Added new reference: {reference.title} -> status={reference.status}")

        await session.commit()
