"""Database connection and session lifecycle manager."""

from __future__ import annotations

from contextlib import asynccontextmanager
from typing import AsyncGenerator

from sqlalchemy.ext.asyncio import (
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)

from reviewer.config import get_settings
from reviewer.database.models import Base
from reviewer.logging import get_logger

logger = get_logger(__name__)

# Core SQLAlchemy engine and sessionmaker placeholders
_engine = None
_sessionmaker = None


def get_engine():
    """Get or initialize the global database engine."""
    global _engine
    if _engine is None:
        settings = get_settings()
        
        # Check SQLite vs Postgres and configure connection pools accordingly
        if settings.is_demo:
            # SQLite does not support standard server pools, use simple engine
            _engine = create_async_engine(
                settings.database_url,
                echo=settings.debug,
            )
        else:
            # PostgreSQL connection pool optimized for production environments
            _engine = create_async_engine(
                settings.database_url,
                pool_size=10,
                max_overflow=20,
                pool_timeout=30,
                pool_recycle=1800,
                echo=settings.debug,
            )
    return _engine


def get_sessionmaker():
    """Get or initialize the session maker factory."""
    global _sessionmaker
    if _sessionmaker is None:
        engine = get_engine()
        _sessionmaker = async_sessionmaker(
            bind=engine,
            class_=AsyncSession,
            expire_on_commit=False,
        )
    return _sessionmaker


@asynccontextmanager
async def get_session() -> AsyncGenerator[AsyncSession, None]:
    """Provide a transactional database session context."""
    session_factory = get_sessionmaker()
    async with session_factory() as session:
        try:
            yield session
            await session.commit()
        except Exception:
            await session.rollback()
            raise


async def init_db() -> None:
    """Create database tables if they do not exist."""
    engine = get_engine()
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    logger.info("database_tables_verified")


async def close_db() -> None:
    """Clean up and close the global database engine."""
    global _engine
    if _engine is not None:
        await _engine.dispose()
        _engine = None
        logger.info("database_engine_closed")
