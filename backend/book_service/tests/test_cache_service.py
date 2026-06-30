"""Unit tests for Redis cache service."""

import json
from unittest.mock import AsyncMock, patch

import pytest
import pytest_asyncio

from book_service.services.cache_service import CacheService


@pytest_asyncio.fixture
def mock_redis():
    """Create a mock Redis async client."""
    redis = AsyncMock()
    return redis


@pytest_asyncio.fixture
def cache_service(mock_redis):
    """Create a CacheService with mocked Redis."""
    return CacheService(redis_client=mock_redis)


@pytest.mark.asyncio
async def test_get_book_cache_hit(cache_service, mock_redis):
    """get_book should return deserialized data on cache hit."""
    book_data = {"id": "abc-123", "title": "Test Book", "author": "Author"}
    mock_redis.get.return_value = json.dumps(book_data)

    result = await cache_service.get_book("abc-123")

    assert result == book_data
    mock_redis.get.assert_called_once_with("book:abc-123")


@pytest.mark.asyncio
async def test_get_book_cache_miss(cache_service, mock_redis):
    """get_book should return None on cache miss."""
    mock_redis.get.return_value = None

    result = await cache_service.get_book("missing-id")

    assert result is None
    mock_redis.get.assert_called_once_with("book:missing-id")


@pytest.mark.asyncio
async def test_get_book_redis_unavailable(cache_service, mock_redis):
    """get_book should return None and log warning when Redis fails."""
    mock_redis.get.side_effect = ConnectionError("Redis down")

    with patch("book_service.services.cache_service.logger") as mock_logger:
        result = await cache_service.get_book("any-id")

    assert result is None
    mock_logger.warning.assert_called_once_with("Valkey unavailable for cache read")


@pytest.mark.asyncio
async def test_set_book_stores_data(cache_service, mock_redis):
    """set_book should store JSON-serialized data with TTL."""
    book_data = {"id": "abc-123", "title": "Test Book"}

    await cache_service.set_book("abc-123", book_data)

    mock_redis.set.assert_called_once_with(
        "book:abc-123",
        json.dumps(book_data, default=str),
        ex=300,
    )


@pytest.mark.asyncio
async def test_set_book_custom_ttl(cache_service, mock_redis):
    """set_book should use the provided custom TTL."""
    book_data = {"id": "abc-123", "title": "Test Book"}

    await cache_service.set_book("abc-123", book_data, ttl=600)

    mock_redis.set.assert_called_once_with(
        "book:abc-123",
        json.dumps(book_data, default=str),
        ex=600,
    )


@pytest.mark.asyncio
async def test_set_book_redis_unavailable(cache_service, mock_redis):
    """set_book should silently handle Redis failures with a warning."""
    mock_redis.set.side_effect = ConnectionError("Redis down")

    with patch("book_service.services.cache_service.logger") as mock_logger:
        await cache_service.set_book("abc-123", {"title": "Book"})

    mock_logger.warning.assert_called_once_with("Valkey unavailable for cache write")


@pytest.mark.asyncio
async def test_invalidate_book_deletes_key(cache_service, mock_redis):
    """invalidate_book should delete the cache key."""
    await cache_service.invalidate_book("abc-123")

    mock_redis.delete.assert_called_once_with("book:abc-123")


@pytest.mark.asyncio
async def test_invalidate_book_redis_unavailable(cache_service, mock_redis):
    """invalidate_book should silently handle Redis failures with a warning."""
    mock_redis.delete.side_effect = ConnectionError("Redis down")

    with patch("book_service.services.cache_service.logger") as mock_logger:
        await cache_service.invalidate_book("abc-123")

    mock_logger.warning.assert_called_once_with(
        "Valkey unavailable for cache invalidation"
    )


@pytest.mark.asyncio
async def test_key_format_uses_book_prefix(cache_service, mock_redis):
    """All methods should use the key format 'book:{book_id}'."""
    mock_redis.get.return_value = None
    book_id = "550e8400-e29b-41d4-a716-446655440000"

    await cache_service.get_book(book_id)
    mock_redis.get.assert_called_with(f"book:{book_id}")

    await cache_service.set_book(book_id, {"id": book_id})
    mock_redis.set.assert_called_with(
        f"book:{book_id}",
        json.dumps({"id": book_id}, default=str),
        ex=300,
    )

    await cache_service.invalidate_book(book_id)
    mock_redis.delete.assert_called_with(f"book:{book_id}")
