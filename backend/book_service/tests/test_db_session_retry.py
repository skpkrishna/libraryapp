"""Tests for database session retry logic with exponential backoff.

Validates that get_db_session retries on OperationalError up to 3 times
with exponential backoff (1s, 2s, 4s), and raises HTTP 503 when exhausted.

**Validates: Requirements 10.6, 8.6**
"""

import importlib
import sys
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from fastapi import HTTPException
from sqlalchemy.exc import OperationalError


def _make_op_error(msg="connection refused"):
    """Create a SQLAlchemy OperationalError."""
    return OperationalError(msg, {}, Exception(msg))


@pytest.fixture(autouse=True)
def mock_engine_creation(monkeypatch):
    """Mock the engine creation to avoid needing asyncpg installed.

    Patches create_async_engine before the session module is imported.
    """
    monkeypatch.setenv("DATABASE_URL", "postgresql+asyncpg://x:x@localhost/test")
    monkeypatch.setenv("REDIS_URL", "redis://localhost:6379/0")
    monkeypatch.setenv("JWT_SECRET_KEY", "test-secret")


@pytest.fixture
def session_module():
    """Import (or reimport) the session module with mocked engine."""
    # Remove cached module to allow fresh import with mocks
    mods_to_remove = [k for k in sys.modules if "book_service.db" in k]
    for mod in mods_to_remove:
        del sys.modules[mod]
    # Also clear config cache
    config_mods = [k for k in sys.modules if "book_service.config" in k]
    for mod in config_mods:
        del sys.modules[mod]

    with patch("sqlalchemy.ext.asyncio.create_async_engine", return_value=MagicMock()):
        import book_service.db.session as mod
        yield mod

    # Clean up
    mods_to_remove = [k for k in sys.modules if "book_service.db" in k]
    for mod in mods_to_remove:
        del sys.modules[mod]


@pytest.mark.asyncio
async def test_get_db_session_success(session_module):
    """Session is yielded successfully on first attempt."""
    mock_session = AsyncMock()
    mock_ctx = AsyncMock()
    mock_ctx.__aenter__ = AsyncMock(return_value=mock_session)
    mock_ctx.__aexit__ = AsyncMock(return_value=None)

    with patch.object(
        session_module, "async_session_factory", return_value=mock_ctx
    ):
        gen = session_module.get_db_session()
        session = await gen.__anext__()
        assert session is mock_session


@pytest.mark.asyncio
async def test_get_db_session_retries_on_operational_error(session_module):
    """Session retries and succeeds after transient OperationalError."""
    mock_session = AsyncMock()
    mock_ctx_success = AsyncMock()
    mock_ctx_success.__aenter__ = AsyncMock(return_value=mock_session)
    mock_ctx_success.__aexit__ = AsyncMock(return_value=None)

    mock_ctx_fail = AsyncMock()
    mock_ctx_fail.__aenter__ = AsyncMock(side_effect=_make_op_error())

    call_count = 0

    def factory_side_effect():
        nonlocal call_count
        call_count += 1
        if call_count == 1:
            return mock_ctx_fail
        return mock_ctx_success

    with patch.object(
        session_module, "async_session_factory", side_effect=factory_side_effect
    ), patch.object(session_module.asyncio, "sleep", new_callable=AsyncMock) as mock_sleep:
        gen = session_module.get_db_session()
        session = await gen.__anext__()
        assert session is mock_session
        # Should have slept 1s (first retry backoff)
        mock_sleep.assert_called_once_with(1)


@pytest.mark.asyncio
async def test_get_db_session_raises_503_after_max_retries(session_module):
    """HTTP 503 is raised after 3 failed retries."""
    mock_ctx = AsyncMock()
    mock_ctx.__aenter__ = AsyncMock(side_effect=_make_op_error())

    with patch.object(
        session_module, "async_session_factory", return_value=mock_ctx
    ), patch.object(session_module.asyncio, "sleep", new_callable=AsyncMock) as mock_sleep:
        gen = session_module.get_db_session()
        with pytest.raises(HTTPException) as exc_info:
            await gen.__anext__()

        assert exc_info.value.status_code == 503
        assert "Database connection failed after retries" in exc_info.value.detail
        # Should have slept 3 times: 1s, 2s, 4s
        assert mock_sleep.call_count == 3
        mock_sleep.assert_any_call(1)
        mock_sleep.assert_any_call(2)
        mock_sleep.assert_any_call(4)


@pytest.mark.asyncio
async def test_get_db_session_exponential_backoff_delays(session_module):
    """Verify exponential backoff delay sequence: 1s, 2s, 4s."""
    mock_ctx = AsyncMock()
    mock_ctx.__aenter__ = AsyncMock(side_effect=_make_op_error("timeout"))

    sleep_calls = []

    async def track_sleep(delay):
        sleep_calls.append(delay)

    with patch.object(
        session_module, "async_session_factory", return_value=mock_ctx
    ), patch.object(session_module.asyncio, "sleep", side_effect=track_sleep):
        gen = session_module.get_db_session()
        with pytest.raises(HTTPException):
            await gen.__anext__()

        assert sleep_calls == [1, 2, 4]


@pytest.mark.asyncio
async def test_get_db_session_non_operational_error_not_retried(session_module):
    """Non-OperationalError exceptions are not retried and propagate immediately."""
    mock_ctx = AsyncMock()
    mock_ctx.__aenter__ = AsyncMock(side_effect=RuntimeError("unexpected"))

    with patch.object(
        session_module, "async_session_factory", return_value=mock_ctx
    ), patch.object(session_module.asyncio, "sleep", new_callable=AsyncMock) as mock_sleep:
        gen = session_module.get_db_session()
        with pytest.raises(RuntimeError, match="unexpected"):
            await gen.__anext__()

        # Should not have retried
        mock_sleep.assert_not_called()
