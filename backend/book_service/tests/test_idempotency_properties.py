"""Property-based tests for Idempotency Middleware.

Uses Hypothesis to verify universal correctness properties for the idempotency
middleware behavior across many generated inputs.

**Validates: Requirements 3.2, 3.3, 3.5, 3.7**
"""

import json
import uuid
from unittest.mock import AsyncMock, patch

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from hypothesis import given, settings, strategies as st

from book_service.auth.jwt import create_access_token
from book_service.middleware.idempotency import IdempotencyMiddleware


# ---------------------------------------------------------------------------
# Hypothesis Strategies
# ---------------------------------------------------------------------------

# Valid idempotency keys: 1-128 characters, alphanumeric
idempotency_key_strategy = st.text(
    min_size=1,
    max_size=128,
    alphabet=st.sampled_from(
        "abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789"
    ),
)

# User IDs as UUID strings
user_id_strategy = st.builds(lambda: str(uuid.uuid4()))

# HTTP methods that trigger idempotency (state-changing)
http_method_strategy = st.sampled_from(["POST", "PUT", "DELETE"])

# Paths for the test app
path_strategy = st.sampled_from([
    "/api/v1/books",
    "/api/v1/books/123",
    "/api/v1/books/456",
    "/api/v1/borrows",
    "/api/v1/borrows/789/return",
])

# HTTP status codes that could be cached
status_code_strategy = st.sampled_from([200, 201, 204, 400, 404, 409, 422])

# Response body (simple JSON)
response_body_strategy = st.fixed_dictionaries({
    "id": st.builds(lambda: str(uuid.uuid4())),
    "message": st.text(min_size=1, max_size=50, alphabet=st.characters(
        whitelist_categories=("L", "N", "Z"),
    )),
})


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _create_test_app() -> FastAPI:
    """Create a minimal FastAPI app with idempotency middleware for testing."""
    app = FastAPI()
    app.add_middleware(
        IdempotencyMiddleware,
        redis_url="redis://localhost:6379/0",
        ttl=86400,
    )

    @app.post("/api/v1/books")
    async def create_book():
        return {"id": "book-1", "title": "Test Book", "status": "created"}

    @app.post("/api/v1/books/123")
    async def create_book_123():
        return {"id": "book-123", "title": "Book 123"}

    @app.post("/api/v1/books/456")
    async def create_book_456():
        return {"id": "book-456", "title": "Book 456"}

    @app.put("/api/v1/books")
    async def update_books():
        return {"message": "updated"}

    @app.put("/api/v1/books/123")
    async def update_book_123():
        return {"id": "book-123", "title": "Updated 123"}

    @app.put("/api/v1/books/456")
    async def update_book_456():
        return {"id": "book-456", "title": "Updated 456"}

    @app.delete("/api/v1/books")
    async def delete_books():
        return {"message": "deleted"}

    @app.delete("/api/v1/books/123")
    async def delete_book_123():
        return {"message": "deleted 123"}

    @app.delete("/api/v1/books/456")
    async def delete_book_456():
        return {"message": "deleted 456"}

    @app.post("/api/v1/borrows")
    async def create_borrow():
        return {"id": "borrow-1", "status": "active"}

    @app.post("/api/v1/borrows/789/return")
    async def return_borrow():
        return {"id": "borrow-789", "status": "returned"}

    @app.put("/api/v1/borrows")
    async def update_borrows():
        return {"message": "updated borrows"}

    @app.put("/api/v1/borrows/789/return")
    async def update_borrow_return():
        return {"message": "updated return"}

    @app.delete("/api/v1/borrows")
    async def delete_borrows():
        return {"message": "deleted borrows"}

    @app.delete("/api/v1/borrows/789/return")
    async def delete_borrow_return():
        return {"message": "deleted return"}

    return app


def _get_auth_header(user_id: str = "user-123", role: str = "staff") -> dict:
    """Generate a valid Authorization header with a JWT token."""
    token = create_access_token(user_id, role)
    return {"Authorization": f"Bearer {token}"}


def _make_mock_redis(cached_data: str | None = None, lock_acquired: bool = True):
    """Create a mock Redis client.

    Args:
        cached_data: If provided, redis.get returns this JSON string.
        lock_acquired: If True, redis.set(nx=True) returns True (lock acquired).
    """
    mock_redis = AsyncMock()
    mock_redis.get = AsyncMock(return_value=cached_data)
    mock_redis.set = AsyncMock(return_value=lock_acquired)
    mock_redis.delete = AsyncMock()
    mock_redis.aclose = AsyncMock()
    return mock_redis


# ---------------------------------------------------------------------------
# Property 4: Idempotency Response Round-Trip
# ---------------------------------------------------------------------------
# Feature: library-management-system, Property 4: Idempotency Response Round-Trip


@pytest.mark.asyncio
@settings(max_examples=100)
@given(
    idempotency_key=idempotency_key_strategy,
    original_status_code=status_code_strategy,
    original_body=response_body_strategy,
    method=http_method_strategy,
    path=path_strategy,
)
async def test_property_4_idempotency_response_round_trip(
    idempotency_key, original_status_code, original_body, method, path
):
    """For any valid idempotency key and any successful request, replaying the
    same request with the same key returns the exact same HTTP status code and
    response body without re-executing the operation.

    **Validates: Requirements 3.2, 3.3**
    """
    app = _create_test_app()
    user_id = "user-roundtrip"
    body_str = json.dumps(original_body)

    # Simulate a cached response from a previous execution
    cached_data = json.dumps({
        "method": method,
        "path": path,
        "status_code": original_status_code,
        "body": body_str,
    })

    mock_redis = _make_mock_redis(cached_data=cached_data)

    with patch("book_service.middleware.idempotency.aioredis.from_url", return_value=mock_redis):
        client = TestClient(app, raise_server_exceptions=False)
        headers = {
            **_get_auth_header(user_id=user_id),
            "X-Idempotency-Key": idempotency_key,
        }

        # Send the replayed request with the same method and path
        if method == "POST":
            response = client.post(path, headers=headers)
        elif method == "PUT":
            response = client.put(path, headers=headers)
        elif method == "DELETE":
            response = client.delete(path, headers=headers)

    # The replayed request should return the identical status code and body
    assert response.status_code == original_status_code
    assert response.json() == original_body

    # Verify the operation was NOT re-executed: the lock (set with nx) should
    # NOT have been called since the cached response was found first
    # The redis.get was called to check cache, but redis.set for lock was not
    mock_redis.get.assert_called_once()
    # set() should not be called since we returned from cache
    mock_redis.set.assert_not_called()


# ---------------------------------------------------------------------------
# Property 5: User-Scoped Idempotency Isolation
# ---------------------------------------------------------------------------
# Feature: library-management-system, Property 5: User-Scoped Idempotency Isolation


@pytest.mark.asyncio
@settings(max_examples=100)
@given(
    idempotency_key=idempotency_key_strategy,
    user_id_1=user_id_strategy,
    user_id_2=user_id_strategy,
)
async def test_property_5_user_scoped_idempotency_isolation(
    idempotency_key, user_id_1, user_id_2
):
    """For any two distinct user_ids using the same idempotency key value,
    their cached responses are independent — one user's cached response is NOT
    returned to the other user.

    **Validates: Requirements 3.5**
    """
    # Ensure users are distinct
    if user_id_1 == user_id_2:
        return  # Skip trivial case where UUIDs collide (astronomically rare)

    app = _create_test_app()
    method = "POST"
    path = "/api/v1/books"

    # User 1's cached response
    user1_body = json.dumps({"id": "user1-book", "message": "user1 response"})
    user1_cached = json.dumps({
        "method": method,
        "path": path,
        "status_code": 201,
        "body": user1_body,
    })

    # Track which cache key is used for each get() call
    cache_store = {
        f"idempotency:{user_id_1}:{idempotency_key}": user1_cached,
    }

    mock_redis = AsyncMock()
    mock_redis.get = AsyncMock(side_effect=lambda key: cache_store.get(key))
    mock_redis.set = AsyncMock(return_value=True)
    mock_redis.delete = AsyncMock()
    mock_redis.aclose = AsyncMock()

    with patch("book_service.middleware.idempotency.aioredis.from_url", return_value=mock_redis):
        client = TestClient(app, raise_server_exceptions=False)

        # User 1 replays their request — should get cached response
        headers_user1 = {
            **_get_auth_header(user_id=user_id_1),
            "X-Idempotency-Key": idempotency_key,
        }
        response_user1 = client.post(path, headers=headers_user1)

        # User 2 sends the same key — should NOT get user 1's cached response
        headers_user2 = {
            **_get_auth_header(user_id=user_id_2),
            "X-Idempotency-Key": idempotency_key,
        }
        response_user2 = client.post(path, headers=headers_user2)

    # User 1 gets the cached response
    assert response_user1.status_code == 201
    assert response_user1.json() == {"id": "user1-book", "message": "user1 response"}

    # User 2 gets the freshly executed response (NOT user 1's cache)
    # The fresh endpoint returns {"id": "book-1", "title": "Test Book", "status": "created"}
    assert response_user2.status_code == 200
    assert response_user2.json() == {"id": "book-1", "title": "Test Book", "status": "created"}

    # Verify the middleware looked up different cache keys for each user
    get_calls = mock_redis.get.call_args_list
    assert get_calls[0][0][0] == f"idempotency:{user_id_1}:{idempotency_key}"
    assert get_calls[1][0][0] == f"idempotency:{user_id_2}:{idempotency_key}"


# ---------------------------------------------------------------------------
# Property 6: Idempotency Key Mismatch Detection
# ---------------------------------------------------------------------------
# Feature: library-management-system, Property 6: Idempotency Key Mismatch Detection


@pytest.mark.asyncio
@settings(max_examples=100)
@given(
    idempotency_key=idempotency_key_strategy,
    original_method=http_method_strategy,
    original_path=path_strategy,
    new_method=http_method_strategy,
    new_path=path_strategy,
)
async def test_property_6_idempotency_key_mismatch_detection(
    idempotency_key, original_method, original_path, new_method, new_path
):
    """For any cached idempotency entry stored for a specific method and path,
    a subsequent request with the same key but a different HTTP method or
    endpoint path returns 422.

    **Validates: Requirements 3.7**
    """
    # Only test when there IS a mismatch (different method or different path)
    if original_method == new_method and original_path == new_path:
        return  # Skip — no mismatch to detect

    app = _create_test_app()
    user_id = "user-mismatch"

    # Simulate a cached response from the original request
    cached_data = json.dumps({
        "method": original_method,
        "path": original_path,
        "status_code": 201,
        "body": '{"id": "original"}',
    })

    mock_redis = _make_mock_redis(cached_data=cached_data)

    with patch("book_service.middleware.idempotency.aioredis.from_url", return_value=mock_redis):
        client = TestClient(app, raise_server_exceptions=False)
        headers = {
            **_get_auth_header(user_id=user_id),
            "X-Idempotency-Key": idempotency_key,
        }

        # Send request with DIFFERENT method or path but SAME idempotency key
        if new_method == "POST":
            response = client.post(new_path, headers=headers)
        elif new_method == "PUT":
            response = client.put(new_path, headers=headers)
        elif new_method == "DELETE":
            response = client.delete(new_path, headers=headers)

    # Should get 422 for idempotency key mismatch
    assert response.status_code == 422
    body = response.json()
    assert body["error"]["code"] == "UNPROCESSABLE_ENTITY"
    assert "idempotency" in body["error"]["message"].lower() or "mismatch" in body["error"]["message"].lower()
