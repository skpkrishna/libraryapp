"""Auth middleware and role-based access control for the Book Service."""

from typing import Callable

import redis.asyncio as aioredis
from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from book_service.auth.jwt import decode_token
from book_service.config import get_settings

# HTTP Bearer scheme — auto_error=False so we can provide a custom 401 message
_bearer_scheme = HTTPBearer(auto_error=False)

# Account lockout constants
MAX_FAILED_ATTEMPTS = 5
LOCKOUT_TTL_SECONDS = 900  # 15 minutes


def _get_valkey() -> aioredis.Redis:
    """Create a Valkey client from settings."""
    settings = get_settings()
    return aioredis.from_url(settings.valkey_url, decode_responses=True)


async def get_current_user(
    credentials: HTTPAuthorizationCredentials | None = Depends(_bearer_scheme),
) -> dict:
    """FastAPI dependency that extracts and validates JWT from the Authorization header.

    Returns a dict with user_id and role on success.

    Raises:
        HTTPException 401: If no token is provided, the format is invalid,
            or the token fails validation.
    """
    if credentials is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Not authenticated",
            headers={"WWW-Authenticate": "Bearer"},
        )

    token = credentials.credentials
    # decode_token raises HTTPException 401 on invalid/expired tokens
    payload = decode_token(token)

    user_id = payload.get("sub")
    role = payload.get("role")

    if not user_id or not role:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid token",
            headers={"WWW-Authenticate": "Bearer"},
        )

    if role not in ("admin", "staff", "member"):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid token",
            headers={"WWW-Authenticate": "Bearer"},
        )

    return {"user_id": user_id, "role": role}


def require_role(*roles: str) -> Callable:
    """Factory that returns a FastAPI dependency checking the user's role.

    Usage:
        @router.post("/books", dependencies=[Depends(require_role("staff", "admin"))])
        async def create_book(...): ...

    Or as a parameter dependency:
        async def create_book(user=Depends(require_role("staff", "admin"))): ...

    Args:
        *roles: The allowed roles for the endpoint.

    Returns:
        A FastAPI dependency function that validates the user's role.
    """
    allowed_roles = set(roles)

    async def _role_checker(
        current_user: dict = Depends(get_current_user),
    ) -> dict:
        """Check if the current user's role is in the allowed set.

        Returns the current_user dict if authorized.

        Raises:
            HTTPException 403: If the user's role is not in the allowed set.
        """
        if current_user["role"] not in allowed_roles:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Forbidden",
            )
        return current_user

    return _role_checker


# ---------------------------------------------------------------------------
# Account Lockout Logic (Valkey-based)
# ---------------------------------------------------------------------------


async def check_account_lock(email: str) -> None:
    """Check if an account is locked due to too many failed login attempts.

    Args:
        email: The email address to check.

    Raises:
        HTTPException 429: If the account is currently locked.
    """
    r = _get_valkey()
    try:
        lock_key = f"account_lock:{email}"
        is_locked = await r.exists(lock_key)
        if is_locked:
            raise HTTPException(
                status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                detail="Account locked due to too many failed login attempts. Try again later.",
            )
    finally:
        await r.aclose()


async def record_failed_attempt(email: str) -> None:
    """Record a failed login attempt and lock the account after 5 failures.

    Increments the failed attempt counter with a 15-minute TTL.
    If the count reaches MAX_FAILED_ATTEMPTS, sets the account lock key
    with a 15-minute TTL.

    Args:
        email: The email address of the failed login attempt.
    """
    r = _get_valkey()
    try:
        attempts_key = f"login_attempts:{email}"
        lock_key = f"account_lock:{email}"

        # Increment the failed attempts counter
        attempts = await r.incr(attempts_key)

        # Set TTL on first attempt (when counter goes from 0 to 1)
        if attempts == 1:
            await r.expire(attempts_key, LOCKOUT_TTL_SECONDS)

        # Lock the account if threshold is reached
        if attempts >= MAX_FAILED_ATTEMPTS:
            await r.set(lock_key, "1", ex=LOCKOUT_TTL_SECONDS)
    finally:
        await r.aclose()


async def reset_login_attempts(email: str) -> None:
    """Reset the failed login attempts counter on successful login.

    Args:
        email: The email address to reset attempts for.
    """
    r = _get_valkey()
    try:
        attempts_key = f"login_attempts:{email}"
        await r.delete(attempts_key)
    finally:
        await r.aclose()
