"""Unit tests for distributed lock service."""

import asyncio
from unittest.mock import AsyncMock, patch

import pytest
import pytest_asyncio

from borrow_service.services.lock_service import DistributedLockService


@pytest_asyncio.fixture
def mock_redis():
    """Create a mock Redis async client."""
    return AsyncMock()


@pytest_asyncio.fixture
def lock_service(mock_redis):
    """Create a DistributedLockService with mocked Redis and config."""
    with patch("borrow_service.services.lock_service.get_settings") as mock_settings:
        settings = mock_settings.return_value
        settings.lock_timeout_seconds = 5.0
        settings.lock_expiry_seconds = 10
        service = DistributedLockService(redis=mock_redis)
    return service


@pytest.mark.asyncio
async def test_acquire_success(lock_service, mock_redis):
    """acquire should return a lock_id when SET NX succeeds on first attempt."""
    mock_redis.set.return_value = True

    lock_id = await lock_service.acquire("book:abc-123")

    assert lock_id is not None
    assert isinstance(lock_id, str)
    assert len(lock_id) == 36  # UUID format
    mock_redis.set.assert_called_once_with(
        "lock:book:abc-123", lock_id, nx=True, ex=10
    )


@pytest.mark.asyncio
async def test_acquire_uses_lock_key_format(lock_service, mock_redis):
    """acquire should use lock key format: lock:{resource}."""
    mock_redis.set.return_value = True

    await lock_service.acquire("book:some-uuid")

    call_args = mock_redis.set.call_args
    assert call_args[0][0] == "lock:book:some-uuid"


@pytest.mark.asyncio
async def test_acquire_timeout_returns_none(lock_service, mock_redis):
    """acquire should return None when SET NX never succeeds within timeout."""
    mock_redis.set.return_value = False

    lock_id = await lock_service.acquire("book:abc-123", timeout=0.1)

    assert lock_id is None


@pytest.mark.asyncio
async def test_acquire_retries_until_success(lock_service, mock_redis):
    """acquire should spin-wait and retry until lock is obtained."""
    # Fail twice, then succeed
    mock_redis.set.side_effect = [False, False, True]

    lock_id = await lock_service.acquire("book:abc-123", timeout=1.0)

    assert lock_id is not None
    assert mock_redis.set.call_count == 3


@pytest.mark.asyncio
async def test_acquire_uses_config_expiry(lock_service, mock_redis):
    """acquire should use the configured lock_expiry_seconds."""
    mock_redis.set.return_value = True

    await lock_service.acquire("book:abc-123")

    call_args = mock_redis.set.call_args
    assert call_args[1]["ex"] == 10 or call_args[0][4] == 10 if len(call_args[0]) > 4 else call_args[1].get("ex") == 10


@pytest.mark.asyncio
async def test_acquire_default_timeout_from_config(lock_service, mock_redis):
    """acquire should use lock_timeout_seconds from config as default timeout."""
    assert lock_service.default_timeout == 5.0


@pytest.mark.asyncio
async def test_release_success(lock_service, mock_redis):
    """release should return True when Lua eval returns 1 (lock owned by us)."""
    mock_redis.eval.return_value = 1

    result = await lock_service.release("book:abc-123", "my-lock-id")

    assert result is True
    mock_redis.eval.assert_called_once_with(
        DistributedLockService.RELEASE_SCRIPT, 1, "lock:book:abc-123", "my-lock-id"
    )


@pytest.mark.asyncio
async def test_release_not_owner(lock_service, mock_redis):
    """release should return False when Lua eval returns 0 (lock not owned)."""
    mock_redis.eval.return_value = 0

    result = await lock_service.release("book:abc-123", "wrong-lock-id")

    assert result is False


@pytest.mark.asyncio
async def test_release_uses_correct_key_format(lock_service, mock_redis):
    """release should construct key as lock:{resource}."""
    mock_redis.eval.return_value = 1

    await lock_service.release("book:xyz-789", "lock-id-123")

    call_args = mock_redis.eval.call_args[0]
    assert call_args[2] == "lock:book:xyz-789"
    assert call_args[3] == "lock-id-123"


@pytest.mark.asyncio
async def test_acquire_and_release_roundtrip(lock_service, mock_redis):
    """acquire then release with same lock_id should use consistent key."""
    mock_redis.set.return_value = True
    mock_redis.eval.return_value = 1

    resource = "book:test-book-id"
    lock_id = await lock_service.acquire(resource)
    result = await lock_service.release(resource, lock_id)

    assert result is True
    # Both should use the same key
    set_key = mock_redis.set.call_args[0][0]
    eval_key = mock_redis.eval.call_args[0][2]
    assert set_key == eval_key == f"lock:{resource}"
