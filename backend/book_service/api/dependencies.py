"""Book Service API dependencies.

Provides FastAPI dependency functions for database sessions and cache services.
"""

import redis.asyncio as aioredis

from book_service.config import get_settings
from book_service.db.session import get_db_session  # noqa: F401 — re-exported
from book_service.services.cache_service import CacheService


async def get_cache_service() -> CacheService:
    """FastAPI dependency that creates a Valkey client and returns a CacheService instance.

    The Valkey client is constructed from the configured valkey_url.
    """
    settings = get_settings()
    redis_client = aioredis.from_url(settings.valkey_url, decode_responses=True)
    return CacheService(redis_client)
