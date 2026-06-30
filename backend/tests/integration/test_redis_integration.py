"""Integration tests for Redis cache and distributed locks.

Tests verify the full interaction patterns of CacheService and
DistributedLockService using mocked Redis (AsyncMock) to simulate
cache hit/miss paths, TTL, invalidation, lock lifecycle, and
Redis unavailability scenarios.

Validates: Requirements 9.1, 9.2, 9.3, 9.5, 5.1, 5.6
"""

import asyncio
import json
from unittest.mock import AsyncMock, patch

import pytest
import pytest_asyncio

from book_service.services.cache_service import CacheService
from borrow_service.services.lock_service import DistributedLockService


# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------


@pytest_asyncio.fixture
def mock_redis_cache():
    """Create a mock Redis client for CacheService tests."""
    redis = AsyncMock()
    return redis


@pytest_asyncio.fixture
def cache_service(mock_redis_cache):
    """Create a CacheService with mocked Redis and settings."""
    with patch("book_service.services.cache_service.get_settings") as mock_settings:
        settings = mock_settings.return_value
        settings.book_cache_ttl_seconds = 300
        service = CacheService(redis_client=mock_redis_cache)
    return service


@pytest_asyncio.fixture
def mock_redis_lock():
    """Create a mock Redis client for DistributedLockService tests."""
    redis = AsyncMock()
    return redis


@pytest_asyncio.fixture
def lock_service(mock_redis_lock):
    """Create a DistributedLockService with mocked Redis and config."""
    with patch("borrow_service.services.lock_service.get_settings") as mock_settings:
        settings = mock_settings.return_value
        settings.lock_timeout_seconds = 5.0
        settings.lock_expiry_seconds = 10
        service = DistributedLockService(redis=mock_redis_lock)
    return service


# ---------------------------------------------------------------------------
# CacheService Tests
# ---------------------------------------------------------------------------


class TestCacheServiceHitMiss:
    """Test cache hit and miss paths (Requirement 9.1)."""

    @pytest.mark.asyncio
    async def test_cache_hit_returns_data(self, cache_service, mock_redis_cache):
        """get_book returns cached data when the key exists in Redis."""
        book_data = {"id": "abc-123", "title": "Clean Code", "author": "Robert C. Martin"}
        mock_redis_cache.get.return_value = json.dumps(book_data)

        result = await cache_service.get_book("abc-123")

        assert result == book_data
        mock_redis_cache.get.assert_called_once_with("book:abc-123")

    @pytest.mark.asyncio
    async def test_cache_miss_returns_none(self, cache_service, mock_redis_cache):
        """get_book returns None when the key does not exist in Redis."""
        mock_redis_cache.get.return_value = None

        result = await cache_service.get_book("nonexistent-id")

        assert result is None
        mock_redis_cache.get.assert_called_once_with("book:nonexistent-id")


class TestCacheServiceTTL:
    """Test TTL behavior for cached entries (Requirement 9.2)."""

    @pytest.mark.asyncio
    async def test_set_book_uses_default_ttl(self, cache_service, mock_redis_cache):
        """set_book passes the configured TTL (300s) to Redis SET."""
        book_data = {"id": "abc-123", "title": "Refactoring"}
        mock_redis_cache.set.return_value = True

        await cache_service.set_book("abc-123", book_data)

        mock_redis_cache.set.assert_called_once()
        call_kwargs = mock_redis_cache.set.call_args
        # Verify key, serialized data, and TTL
        assert call_kwargs[0][0] == "book:abc-123"
        assert json.loads(call_kwargs[0][1]) == book_data
        assert call_kwargs[1]["ex"] == 300

    @pytest.mark.asyncio
    async def test_set_book_uses_custom_ttl(self, cache_service, mock_redis_cache):
        """set_book uses an explicitly provided TTL over the default."""
        book_data = {"id": "xyz-789", "title": "Design Patterns"}
        mock_redis_cache.set.return_value = True

        await cache_service.set_book("xyz-789", book_data, ttl=600)

        call_kwargs = mock_redis_cache.set.call_args
        assert call_kwargs[1]["ex"] == 600


class TestCacheServiceInvalidation:
    """Test cache invalidation (Requirement 9.3)."""

    @pytest.mark.asyncio
    async def test_invalidate_book_deletes_key(self, cache_service, mock_redis_cache):
        """invalidate_book issues a DELETE for the correct cache key."""
        mock_redis_cache.delete.return_value = 1

        await cache_service.invalidate_book("abc-123")

        mock_redis_cache.delete.assert_called_once_with("book:abc-123")

    @pytest.mark.asyncio
    async def test_invalidate_nonexistent_key_succeeds(self, cache_service, mock_redis_cache):
        """invalidate_book succeeds silently even if the key doesn't exist."""
        mock_redis_cache.delete.return_value = 0

        # Should not raise
        await cache_service.invalidate_book("no-such-book")

        mock_redis_cache.delete.assert_called_once_with("book:no-such-book")


class TestCacheServiceRedisUnavailable:
    """Test graceful degradation when Redis is unavailable (Requirement 9.5)."""

    @pytest.mark.asyncio
    async def test_get_book_returns_none_on_redis_failure(self, cache_service, mock_redis_cache):
        """get_book returns None when Redis raises an exception."""
        mock_redis_cache.get.side_effect = ConnectionError("Redis is down")

        result = await cache_service.get_book("abc-123")

        assert result is None

    @pytest.mark.asyncio
    async def test_set_book_silently_fails_on_redis_error(self, cache_service, mock_redis_cache):
        """set_book does not raise when Redis is unavailable."""
        mock_redis_cache.set.side_effect = ConnectionError("Redis is down")

        # Should not raise
        await cache_service.set_book("abc-123", {"title": "Test"})

    @pytest.mark.asyncio
    async def test_invalidate_book_silently_fails_on_redis_error(self, cache_service, mock_redis_cache):
        """invalidate_book does not raise when Redis is unavailable."""
        mock_redis_cache.delete.side_effect = ConnectionError("Redis is down")

        # Should not raise
        await cache_service.invalidate_book("abc-123")


# ---------------------------------------------------------------------------
# DistributedLockService Tests
# ---------------------------------------------------------------------------


class TestLockAcquisition:
    """Test lock acquisition behavior (Requirement 5.1)."""

    @pytest.mark.asyncio
    async def test_acquire_returns_lock_id_on_success(self, lock_service, mock_redis_lock):
        """acquire returns a UUID lock_id string when SET NX succeeds."""
        mock_redis_lock.set.return_value = True

        lock_id = await lock_service.acquire("book:abc-123")

        assert lock_id is not None
        assert isinstance(lock_id, str)
        assert len(lock_id) == 36  # UUID format

    @pytest.mark.asyncio
    async def test_acquire_uses_nx_and_ex_parameters(self, lock_service, mock_redis_lock):
        """acquire uses SET with NX=True and EX=expiry_seconds."""
        mock_redis_lock.set.return_value = True

        lock_id = await lock_service.acquire("book:abc-123")

        mock_redis_lock.set.assert_called_once_with(
            "lock:book:abc-123", lock_id, nx=True, ex=10
        )


class TestLockRelease:
    """Test lock release via Lua compare-and-delete (Requirement 5.6)."""

    @pytest.mark.asyncio
    async def test_release_returns_true_with_correct_lock_id(self, lock_service, mock_redis_lock):
        """release returns True when Lua eval confirms ownership (returns 1)."""
        mock_redis_lock.eval.return_value = 1

        result = await lock_service.release("book:abc-123", "my-lock-id")

        assert result is True
        mock_redis_lock.eval.assert_called_once_with(
            DistributedLockService.RELEASE_SCRIPT, 1, "lock:book:abc-123", "my-lock-id"
        )

    @pytest.mark.asyncio
    async def test_release_returns_false_wrong_owner(self, lock_service, mock_redis_lock):
        """release returns False when the lock_id doesn't match (eval returns 0)."""
        mock_redis_lock.eval.return_value = 0

        result = await lock_service.release("book:abc-123", "wrong-lock-id")

        assert result is False


class TestLockTimeout:
    """Test lock acquisition timeout (Requirement 5.1)."""

    @pytest.mark.asyncio
    async def test_acquire_returns_none_on_timeout(self, lock_service, mock_redis_lock):
        """acquire returns None when lock cannot be obtained within timeout."""
        mock_redis_lock.set.return_value = False

        lock_id = await lock_service.acquire("book:abc-123", timeout=0.15)

        assert lock_id is None

    @pytest.mark.asyncio
    async def test_acquire_retries_until_timeout(self, lock_service, mock_redis_lock):
        """acquire spin-waits and retries SET NX until timeout expires."""
        mock_redis_lock.set.return_value = False

        await lock_service.acquire("book:abc-123", timeout=0.15)

        # With 50ms sleep intervals and 150ms timeout, expect multiple attempts
        assert mock_redis_lock.set.call_count >= 2


class TestLockExpiry:
    """Test lock expiry parameters (Requirement 5.1)."""

    @pytest.mark.asyncio
    async def test_lock_set_command_uses_correct_nx_and_ex(self, lock_service, mock_redis_lock):
        """SET command uses NX=True (only if not exists) and EX=10 (expiry seconds)."""
        mock_redis_lock.set.return_value = True

        await lock_service.acquire("book:test-id")

        call_kwargs = mock_redis_lock.set.call_args
        assert call_kwargs[1]["nx"] is True
        assert call_kwargs[1]["ex"] == 10


class TestLockConcurrentAccess:
    """Simulate concurrent access to demonstrate lock exclusivity (Requirement 5.1)."""

    @pytest.mark.asyncio
    async def test_second_acquire_fails_while_lock_held(self, lock_service, mock_redis_lock):
        """When a lock is held, a second acquire on the same resource times out."""
        # First acquire succeeds
        mock_redis_lock.set.return_value = True
        first_lock_id = await lock_service.acquire("book:shared-resource")
        assert first_lock_id is not None

        # Simulate lock being held: subsequent SET NX calls return False
        mock_redis_lock.set.return_value = False

        # Second acquire should time out
        second_lock_id = await lock_service.acquire("book:shared-resource", timeout=0.15)
        assert second_lock_id is None

    @pytest.mark.asyncio
    async def test_acquire_succeeds_after_lock_released(self, lock_service, mock_redis_lock):
        """After releasing, another acquire on the same resource succeeds."""
        # First: acquire succeeds
        mock_redis_lock.set.return_value = True
        first_lock_id = await lock_service.acquire("book:shared-resource")
        assert first_lock_id is not None

        # Release succeeds
        mock_redis_lock.eval.return_value = 1
        released = await lock_service.release("book:shared-resource", first_lock_id)
        assert released is True

        # Second acquire succeeds (lock is free again)
        mock_redis_lock.set.return_value = True
        second_lock_id = await lock_service.acquire("book:shared-resource")
        assert second_lock_id is not None
        assert second_lock_id != first_lock_id
