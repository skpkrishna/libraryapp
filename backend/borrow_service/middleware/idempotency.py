"""Idempotency middleware for the Borrow Service.

Ensures that state-changing requests (POST, PUT, DELETE) with the same
X-Idempotency-Key header produce the same response without re-executing
the operation. Cached responses are scoped per authenticated user.

Requirements: 3.1, 3.2, 3.3, 3.4, 3.5, 3.6, 3.7
"""

import json
import logging

import redis.asyncio as aioredis
from jose import JWTError, jwt
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request
from starlette.responses import JSONResponse, Response

from borrow_service.config import get_settings

logger = logging.getLogger(__name__)

# Methods that do not change state — skip idempotency enforcement
_SAFE_METHODS = {"GET", "HEAD", "OPTIONS"}


class IdempotencyMiddleware(BaseHTTPMiddleware):
    """FastAPI/Starlette middleware enforcing request idempotency.

    For every POST/PUT/DELETE request:
    1. Requires a valid X-Idempotency-Key header (1-128 chars).
    2. Scopes the cache key by authenticated user: `idempotency:{user_id}:{key}`.
    3. Returns a cached response if one exists (verifying method+path match).
    4. Returns 409 if a concurrent request with the same key is in progress.
    5. Executes the request, caches the response (TTL 86400s), and releases the lock.
    6. Returns 503 if Valkey is unavailable.
    """

    def __init__(self, app, redis_url: str | None = None, ttl: int | None = None):
        super().__init__(app)
        settings = get_settings()
        self.redis_url = redis_url or settings.valkey_url
        self.ttl = ttl if ttl is not None else settings.idempotency_ttl_seconds

    async def dispatch(self, request: Request, call_next):
        """Process the request through the idempotency pipeline."""
        # Skip safe (non-state-changing) methods
        if request.method in _SAFE_METHODS:
            return await call_next(request)

        # --- Validate X-Idempotency-Key header (Req 3.1, 3.4) ---
        key = request.headers.get("X-Idempotency-Key")
        if not key or len(key) < 1 or len(key) > 128:
            return JSONResponse(
                status_code=400,
                content={
                    "error": {
                        "code": "BAD_REQUEST",
                        "message": "X-Idempotency-Key header required (1-128 chars)",
                    }
                },
            )

        # --- Extract user_id from JWT (Req 3.5) ---
        user_id = self._extract_user_id(request)
        if not user_id:
            # No valid auth context — cannot scope idempotency; let downstream
            # auth middleware handle the 401
            return await call_next(request)

        cache_key = f"idempotency:{user_id}:{key}"
        lock_key = f"idempotency_lock:{user_id}:{key}"

        # --- Valkey operations ---
        try:
            redis = aioredis.from_url(self.redis_url, decode_responses=True)
            try:
                # Check for cached response (Req 3.2)
                cached = await redis.get(cache_key)
                if cached:
                    stored = json.loads(cached)
                    # Verify method+path match (Req 3.7)
                    if stored["method"] != request.method or stored["path"] != request.url.path:
                        return JSONResponse(
                            status_code=422,
                            content={
                                "error": {
                                    "code": "UNPROCESSABLE_ENTITY",
                                    "message": "Idempotency key already used for a different request",
                                }
                            },
                        )
                    # Return the previously stored response (Req 3.2)
                    return Response(
                        content=stored["body"],
                        status_code=stored["status_code"],
                        media_type="application/json",
                    )

                # Acquire in-flight lock (Req 3.6)
                acquired = await redis.set(lock_key, "1", nx=True, ex=30)
                if not acquired:
                    return JSONResponse(
                        status_code=409,
                        content={
                            "error": {
                                "code": "CONFLICT",
                                "message": "A request with this idempotency key is already in progress",
                            }
                        },
                    )

                # Execute the actual request
                response = await call_next(request)

                # Read the response body
                body = b""
                async for chunk in response.body_iterator:
                    body += chunk

                # Cache the response (Req 3.3)
                cache_data = json.dumps(
                    {
                        "method": request.method,
                        "path": request.url.path,
                        "status_code": response.status_code,
                        "body": body.decode("utf-8"),
                    }
                )
                await redis.set(cache_key, cache_data, ex=self.ttl)

                # Return reconstructed response with original headers
                return Response(
                    content=body,
                    status_code=response.status_code,
                    media_type=response.media_type,
                    headers=dict(response.headers),
                )
            finally:
                # Always release the in-flight lock
                try:
                    await redis.delete(lock_key)
                except Exception:
                    pass
                await redis.aclose()

        except (aioredis.ConnectionError, aioredis.RedisError, OSError) as exc:
            logger.error("Valkey unavailable during idempotency check: %s", exc)
            return JSONResponse(
                status_code=503,
                content={
                    "error": {
                        "code": "SERVICE_UNAVAILABLE",
                        "message": "Service temporarily unavailable",
                    }
                },
            )

    def _extract_user_id(self, request: Request) -> str | None:
        """Extract user_id from the JWT in the Authorization header.

        Returns None if no valid token is present (letting downstream auth
        middleware handle the rejection).
        """
        auth_header = request.headers.get("Authorization")
        if not auth_header or not auth_header.startswith("Bearer "):
            return None

        token = auth_header[7:]  # Strip "Bearer " prefix
        settings = get_settings()
        try:
            payload = jwt.decode(
                token,
                settings.jwt_secret_key,
                algorithms=[settings.jwt_algorithm],
            )
            return payload.get("sub")
        except JWTError:
            return None
