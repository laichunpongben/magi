# db.py

from sqlalchemy.ext.asyncio import create_async_engine, async_sessionmaker

from config import POSTGRES_CONNECTION

engine = create_async_engine(POSTGRES_CONNECTION, echo=False, pool_size=10, max_overflow=20)
SessionLocal = async_sessionmaker(engine, expire_on_commit=False)
