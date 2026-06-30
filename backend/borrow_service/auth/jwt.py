"""JWT token validation for the Borrow Service.

This module validates JWT tokens issued by the Book Service using a shared secret.
It does NOT create tokens — only the Book Service issues tokens.
"""

from fastapi import HTTPException, status
from jose import ExpiredSignatureError, JWTError, jwt

from borrow_service.config import get_settings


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
