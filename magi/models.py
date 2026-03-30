# models.py

import enum

from sqlalchemy import create_engine, Column, String, Integer, Boolean, UniqueConstraint, DateTime, func
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.orm import sessionmaker

from config import POSTGRES_CONNECTION

Base = declarative_base()


class ReferenceStatus(str, enum.Enum):
    """Valid values for Reference.status. Kept as a Python enum for documentation
    purposes; the DB column remains a plain String to avoid requiring a migration."""
    PENDING = "pending"
    TITLE_VERIFIED = "title verified"
    TITLE_MISMATCH = "title mismatch"
    PDF_SAVED = "pdf saved"
    PDF_DOWNLOAD_FAILED = "pdf download failed"
    UNEXPECTED_ERROR = "unexpected error"


class Reference(Base):
    __tablename__ = 'references'

    id = Column(Integer, primary_key=True)
    title = Column(String, nullable=False)
    authors = Column(String, nullable=True)
    year = Column(Integer, nullable=True)
    citation = Column(String, nullable=True)
    url = Column(String, nullable=True)
    status = Column(String, nullable=True)  # see ReferenceStatus for valid values
    verified = Column(Boolean, nullable=False, default=False, server_default='false')
    downloaded = Column(Boolean, nullable=False, default=False, server_default='false')
    indexed = Column(Boolean, nullable=False, default=False, server_default='false')
    created_at = Column(DateTime(timezone=True), nullable=False, server_default=func.now())
    updated_at = Column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())

    __table_args__ = (
        UniqueConstraint('title', 'authors', 'year', 'citation', 'url', name='unique_reference'),
    )

class VerifiedReference(Base):
    __tablename__ = 'verified_references'
    id = Column(String, primary_key=True)
    repository = Column(String, nullable=False)
    doi = Column(String, nullable=True)
    title = Column(String, nullable=True)
    authors = Column(String, nullable=True)
    year = Column(Integer, nullable=True)
    citation = Column(String, nullable=True)
    abstract = Column(String, nullable=True)
    summary = Column(String, nullable=True)
    created_at = Column(DateTime(timezone=True), nullable=False, server_default=func.now())
    updated_at = Column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())

engine = create_engine(POSTGRES_CONNECTION, echo=True)
Base.metadata.create_all(engine)

