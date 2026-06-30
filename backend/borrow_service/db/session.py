"""Async database session factory for Borrow Service with connection retry logic."""

import asyncio
import logging
from collections.abc import AsyncGenerator

from fastapi import HTTPException
from sqlalchemy.exc import OperationalError
from sqlalchemy.ext.asyncio import (
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)

from borrow_service.config import get_settings

logger = logging.getLogger(__name__)

# Retry configuration
MAX_RETRIES = 3
BACKOFF_BASE = 1  # seconds (delays: 1s, 2s, 4s)


def _build_engine():
    """Create the async engine from settings."""
    settings = get_settings()
    return create_async_engine(
        settings.database_url,
        pool_size=settings.db_pool_size,
        max_overflow=settings.db_max_overflow,
        echo=False,
    )


engine = _build_engine()

async_session_factory = async_sessionmaker(
    engine,
    class_=AsyncSession,
    expire_on_commit=False,
)


async def get_db_session() -> AsyncGenerator[AsyncSession, None]:
    """Yield an async database session with retry on connection failure.

    Retries up to 3 times with exponential backoff (1s, 2s, 4s) on
    database connection errors. Raises HTTP 503 if all retries are
    exhausted.
    """
    retries = 0
    while True:
        try:
            async with async_session_factory() as session:
                yield session
                return
        except OperationalError as e:
            retries += 1
            if retries > MAX_RETRIES:
                logger.error(
                    "Database connection failed after %d retries: %s",
                    MAX_RETRIES,
                    e,
                )
                raise HTTPException(
                    status_code=503,
                    detail="Database connection failed after retries",
                )
            delay = BACKOFF_BASE * (2 ** (retries - 1))  # 1s, 2s, 4s
            logger.warning(
                "DB connection failed (attempt %d/%d), retrying in %ds: %s",
                retries,
                MAX_RETRIES,
                delay,
                e,
            )
            await asyncio.sleep(delay)
