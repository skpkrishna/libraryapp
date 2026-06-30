"""Unit tests for auth middleware and role-based access control."""

from unittest.mock import AsyncMock, patch

import pytest
from fastapi import HTTPException
from fastapi.security import HTTPAuthorizationCredentials

from book_service.auth.jwt import create_access_token
from book_service.auth.middleware import (
    MAX_FAILED_ATTEMPTS,
    check_account_lock,
    get_current_user,
    record_failed_attempt,
    require_role,
    reset_login_attempts,
)


# ---------------------------------------------------------------------------
# get_current_user tests
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_get_current_user_valid_token():
    """get_current_user should return user_id and role for a valid token."""
    token = create_access_token("user-123", "admin")
    credentials = HTTPAuthorizationCredentials(scheme="Bearer", credentials=token)

    result = await get_current_user(credentials)

    assert result["user_id"] == "user-123"
    assert result["role"] == "admin"


@pytest.mark.asyncio
async def test_get_current_user_no_credentials():
    """get_current_user should raise 401 when no credentials are provided."""
    with pytest.raises(HTTPException) as exc_info:
        await get_current_user(None)
    assert exc_info.value.status_code == 401
    assert exc_info.value.detail == "Not authenticated"


@pytest.mark.asyncio
async def test_get_current_user_invalid_token():
    """get_current_user should raise 401 for an invalid token."""
    credentials = HTTPAuthorizationCredentials(scheme="Bearer", credentials="invalid.token.here")
    with pytest.raises(HTTPException) as exc_info:
        await get_current_user(credentials)
    assert exc_info.value.status_code == 401


@pytest.mark.asyncio
async def test_get_current_user_missing_sub_claim():
    """get_current_user should raise 401 when token has no 'sub' claim."""
    from datetime import datetime, timedelta, timezone

    from jose import jwt

    from book_service.config import get_settings

    settings = get_settings()
    claims = {"role": "admin", "exp": datetime.now(timezone.utc) + timedelta(minutes=60)}
    token = jwt.encode(claims, settings.jwt_secret_key, algorithm=settings.jwt_algorithm)
    credentials = HTTPAuthorizationCredentials(scheme="Bearer", credentials=token)

    with pytest.raises(HTTPException) as exc_info:
        await get_current_user(credentials)
    assert exc_info.value.status_code == 401


@pytest.mark.asyncio
async def test_get_current_user_invalid_role_claim():
    """get_current_user should raise 401 when token has an invalid role."""
    from datetime import datetime, timedelta, timezone

    from jose import jwt

    from book_service.config import get_settings

    settings = get_settings()
    claims = {
        "sub": "user-1",
        "role": "superuser",
        "exp": datetime.now(timezone.utc) + timedelta(minutes=60),
    }
    token = jwt.encode(claims, settings.jwt_secret_key, algorithm=settings.jwt_algorithm)
    credentials = HTTPAuthorizationCredentials(scheme="Bearer", credentials=token)

    with pytest.raises(HTTPException) as exc_info:
        await get_current_user(credentials)
    assert exc_info.value.status_code == 401


@pytest.mark.asyncio
async def test_get_current_user_all_valid_roles():
    """get_current_user should accept all three valid roles."""
    for role in ("admin", "staff", "member"):
        token = create_access_token("user-1", role)
        credentials = HTTPAuthorizationCredentials(scheme="Bearer", credentials=token)
        result = await get_current_user(credentials)
        assert result["role"] == role


# ---------------------------------------------------------------------------
# require_role tests
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_require_role_allowed():
    """require_role should pass when user's role is in the allowed set."""
    checker = require_role("staff", "admin")
    user = {"user_id": "user-1", "role": "staff"}
    result = await checker(current_user=user)
    assert result == user


@pytest.mark.asyncio
async def test_require_role_forbidden():
    """require_role should raise 403 when user's role is not allowed."""
    checker = require_role("staff", "admin")
    user = {"user_id": "user-1", "role": "member"}
    with pytest.raises(HTTPException) as exc_info:
        await checker(current_user=user)
    assert exc_info.value.status_code == 403
    assert exc_info.value.detail == "Forbidden"


@pytest.mark.asyncio
async def test_require_role_admin_only():
    """require_role('admin') should only allow admin."""
    checker = require_role("admin")

    admin_user = {"user_id": "u1", "role": "admin"}
    result = await checker(current_user=admin_user)
    assert result == admin_user

    for role in ("staff", "member"):
        user = {"user_id": "u2", "role": role}
        with pytest.raises(HTTPException) as exc_info:
            await checker(current_user=user)
        assert exc_info.value.status_code == 403


@pytest.mark.asyncio
async def test_require_role_all_roles():
    """require_role with all roles should allow any authenticated user."""
    checker = require_role("admin", "staff", "member")
    for role in ("admin", "staff", "member"):
        user = {"user_id": "u1", "role": role}
        result = await checker(current_user=user)
        assert result == user


# ---------------------------------------------------------------------------
# Account lockout tests (Redis mocked)
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_check_account_lock_not_locked():
    """check_account_lock should not raise when account is not locked."""
    mock_redis = AsyncMock()
    mock_redis.exists = AsyncMock(return_value=0)
    mock_redis.aclose = AsyncMock()

    with patch("book_service.auth.middleware._get_valkey", return_value=mock_redis):
        # Should not raise
        await check_account_lock("test@example.com")

    mock_redis.exists.assert_called_once_with("account_lock:test@example.com")


@pytest.mark.asyncio
async def test_check_account_lock_is_locked():
    """check_account_lock should raise 429 when account is locked."""
    mock_redis = AsyncMock()
    mock_redis.exists = AsyncMock(return_value=1)
    mock_redis.aclose = AsyncMock()

    with patch("book_service.auth.middleware._get_valkey", return_value=mock_redis):
        with pytest.raises(HTTPException) as exc_info:
            await check_account_lock("locked@example.com")
        assert exc_info.value.status_code == 429


@pytest.mark.asyncio
async def test_record_failed_attempt_increments_counter():
    """record_failed_attempt should increment the counter and set TTL on first attempt."""
    mock_redis = AsyncMock()
    mock_redis.incr = AsyncMock(return_value=1)
    mock_redis.expire = AsyncMock()
    mock_redis.set = AsyncMock()
    mock_redis.aclose = AsyncMock()

    with patch("book_service.auth.middleware._get_valkey", return_value=mock_redis):
        await record_failed_attempt("user@test.com")

    mock_redis.incr.assert_called_once_with("login_attempts:user@test.com")
    mock_redis.expire.assert_called_once_with("login_attempts:user@test.com", 900)
    mock_redis.set.assert_not_called()


@pytest.mark.asyncio
async def test_record_failed_attempt_locks_at_threshold():
    """record_failed_attempt should set account lock when attempts reach 5."""
    mock_redis = AsyncMock()
    mock_redis.incr = AsyncMock(return_value=MAX_FAILED_ATTEMPTS)
    mock_redis.expire = AsyncMock()
    mock_redis.set = AsyncMock()
    mock_redis.aclose = AsyncMock()

    with patch("book_service.auth.middleware._get_valkey", return_value=mock_redis):
        await record_failed_attempt("user@test.com")

    mock_redis.set.assert_called_once_with("account_lock:user@test.com", "1", ex=900)


@pytest.mark.asyncio
async def test_record_failed_attempt_no_expire_after_first():
    """record_failed_attempt should not set TTL on subsequent attempts (only first)."""
    mock_redis = AsyncMock()
    mock_redis.incr = AsyncMock(return_value=3)
    mock_redis.expire = AsyncMock()
    mock_redis.set = AsyncMock()
    mock_redis.aclose = AsyncMock()

    with patch("book_service.auth.middleware._get_valkey", return_value=mock_redis):
        await record_failed_attempt("user@test.com")

    mock_redis.expire.assert_not_called()
    mock_redis.set.assert_not_called()


@pytest.mark.asyncio
async def test_reset_login_attempts():
    """reset_login_attempts should delete the attempts key."""
    mock_redis = AsyncMock()
    mock_redis.delete = AsyncMock()
    mock_redis.aclose = AsyncMock()

    with patch("book_service.auth.middleware._get_valkey", return_value=mock_redis):
        await reset_login_attempts("user@test.com")

    mock_redis.delete.assert_called_once_with("login_attempts:user@test.com")
