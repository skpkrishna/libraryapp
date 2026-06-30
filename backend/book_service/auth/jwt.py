"""JWT token creation and validation for the Book Service."""

from datetime import datetime, timedelta, timezone

from fastapi import HTTPException, status
from jose import ExpiredSignatureError, JWTError, jwt

from book_service.config import get_settings


def create_access_token(user_id: str, role: str) -> str:
    """Create a JWT access token with user identity and role claims.

    Args:
        user_id: The unique identifier of the user (stored as 'sub' claim).
        role: The user's role (admin, staff, or member).

    Returns:
        Encoded JWT token string signed with HS256.
    """
    settings = get_settings()
    expire = datetime.now(timezone.utc) + timedelta(minutes=settings.jwt_expiration_minutes)
    claims = {
        "sub": user_id,
        "role": role,
        "exp": expire,
    }
    return jwt.encode(claims, settings.jwt_secret_key, algorithm=settings.jwt_algorithm)


def decode_token(token: str) -> dict:
    """Decode and validate a JWT token.

    Validates the token signature and expiration, returning the decoded claims.

    Args:
        token: The encoded JWT token string.

    Returns:
        Dictionary containing the decoded claims (sub, role, exp).

    Raises:
        HTTPException: 401 if the token is expired, malformed, or has an invalid signature.
    """
    settings = get_settings()
    try:
        payload = jwt.decode(
            token,
            settings.jwt_secret_key,
            algorithms=[settings.jwt_algorithm],
        )
        return payload
    except ExpiredSignatureError:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Token has expired",
        )
    except JWTError:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid token",
        )
