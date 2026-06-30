"""Unit tests for JWT token creation and validation module."""

from datetime import datetime, timedelta, timezone

import pytest
from fastapi import HTTPException
from jose import jwt

from book_service.auth.jwt import create_access_token, decode_token
from book_service.config import get_settings


def test_create_access_token_returns_string():
    """create_access_token should return an encoded JWT string."""
    token = create_access_token("user-123", "admin")
    assert isinstance(token, str)
    assert len(token) > 0


def test_create_access_token_contains_correct_claims():
    """Token should contain sub, role, and exp claims."""
    token = create_access_token("user-abc", "staff")
    claims = decode_token(token)
    assert claims["sub"] == "user-abc"
    assert claims["role"] == "staff"
    assert "exp" in claims


def test_create_access_token_expiration_is_60_minutes():
    """Token expiration should be approximately 60 minutes from creation."""
    before = datetime.now(timezone.utc)
    token = create_access_token("user-1", "member")
    after = datetime.now(timezone.utc)

    claims = decode_token(token)
    exp = datetime.fromtimestamp(claims["exp"], tz=timezone.utc)

    # Allow 2 second tolerance for integer second truncation
    expected_low = before + timedelta(minutes=60) - timedelta(seconds=2)
    expected_high = after + timedelta(minutes=60) + timedelta(seconds=2)
    assert expected_low <= exp <= expected_high


def test_decode_token_valid():
    """decode_token should return correct claims for a valid token."""
    token = create_access_token("user-999", "admin")
    claims = decode_token(token)
    assert claims["sub"] == "user-999"
    assert claims["role"] == "admin"


def test_decode_token_expired_raises_401():
    """decode_token should raise HTTPException 401 for expired tokens."""
    settings = get_settings()
    expired_claims = {
        "sub": "user-expired",
        "role": "member",
        "exp": datetime.now(timezone.utc) - timedelta(minutes=5),
    }
    token = jwt.encode(expired_claims, settings.jwt_secret_key, algorithm=settings.jwt_algorithm)

    with pytest.raises(HTTPException) as exc_info:
        decode_token(token)
    assert exc_info.value.status_code == 401
    assert exc_info.value.detail == "Token has expired"


def test_decode_token_malformed_raises_401():
    """decode_token should raise HTTPException 401 for malformed tokens."""
    with pytest.raises(HTTPException) as exc_info:
        decode_token("not.a.valid.token")
    assert exc_info.value.status_code == 401
    assert exc_info.value.detail == "Invalid token"


def test_decode_token_invalid_signature_raises_401():
    """decode_token should raise HTTPException 401 for tokens with wrong signature."""
    claims = {
        "sub": "user-bad-sig",
        "role": "admin",
        "exp": datetime.now(timezone.utc) + timedelta(minutes=60),
    }
    token = jwt.encode(claims, "wrong-secret-key", algorithm="HS256")

    with pytest.raises(HTTPException) as exc_info:
        decode_token(token)
    assert exc_info.value.status_code == 401
    assert exc_info.value.detail == "Invalid token"


def test_decode_token_empty_string_raises_401():
    """decode_token should raise HTTPException 401 for empty string."""
    with pytest.raises(HTTPException) as exc_info:
        decode_token("")
    assert exc_info.value.status_code == 401
    assert exc_info.value.detail == "Invalid token"


def test_create_access_token_different_roles():
    """Token creation should work for all valid roles."""
    for role in ("admin", "staff", "member"):
        token = create_access_token("user-1", role)
        claims = decode_token(token)
        assert claims["role"] == role
