"""Valkey cache service for book data."""

import json
import logging
from typing import Any

from redis.asyncio import Redis

from book_service.config import get_settings

logger = logging.getLogger(__name__)


class CacheService:
    """Manages Valkey caching for book records.

    Handles cache reads, writes, and invalidation with graceful
    degradation when Valkey is unavailable.
    """

    def __init__(self, redis_client: Redis) -> None:
        self.redis = redis_client
        self._settings = get_settings()

    async def get_book(self, book_id: str) -> dict[str, Any] | None:
        """Get book from cache.

        Returns the cached book data as a dict, or None on cache miss
        or Valkey failure.
        """
        try:
            data = await self.redis.get(f"book:{book_id}")
            if data:
                return json.loads(data)
            return None
        except Exception:
            logger.warning("Valkey unavailable for cache read")
            return None

    async def set_book(self, book_id: str, data: dict[str, Any], ttl: int | None = None) -> None:
        """Store book in cache with TTL.

        Silently fails on Valkey error to allow the application to
        continue serving from the database.
        """
        if ttl is None:
            ttl = self._settings.book_cache_ttl_seconds
        try:
            await self.redis.set(
                f"book:{book_id}",
                json.dumps(data, default=str),
                ex=ttl,
            )
        except Exception:
            logger.warning("Valkey unavailable for cache write")

    async def invalidate_book(self, book_id: str) -> None:
        """Delete book from cache.

        Silently fails on Valkey error to allow the application to
        continue operating without cache.
        """
        try:
            await self.redis.delete(f"book:{book_id}")
        except Exception:
            logger.warning("Valkey unavailable for cache invalidation")
