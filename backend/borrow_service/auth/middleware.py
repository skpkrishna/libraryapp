"""Auth middleware and role-based access control for the Borrow Service."""

from typing import Callable

from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from borrow_service.auth.jwt import decode_token

# HTTP Bearer scheme — auto_error=False so we can provide a custom 401 message
_bearer_scheme = HTTPBearer(auto_error=False)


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
        @router.post("/borrows", dependencies=[Depends(require_role("member", "staff", "admin"))])
        async def create_borrow(...): ...

    Or as a parameter dependency:
        async def create_borrow(user=Depends(require_role("member", "staff", "admin"))): ...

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
