"""Unit tests for the idempotency middleware."""

import json
from unittest.mock import AsyncMock, patch

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from book_service.auth.jwt import create_access_token
from book_service.middleware.idempotency import IdempotencyMiddleware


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
        return {"id": "book-1", "title": "Test Book"}

    @app.get("/api/v1/books")
    async def list_books():
        return [{"id": "book-1"}]

    @app.put("/api/v1/books/1")
    async def update_book():
        return {"id": "book-1", "title": "Updated"}

    @app.delete("/api/v1/books/1")
    async def delete_book():
        return {"message": "deleted"}

    return app


def _get_auth_header(user_id: str = "user-123", role: str = "staff") -> dict:
    """Generate a valid Authorization header."""
    token = create_access_token(user_id, role)
    return {"Authorization": f"Bearer {token}"}


class TestIdempotencyMiddlewareSkipSafeMethods:
    """Tests that GET/HEAD/OPTIONS requests bypass idempotency checks."""

    def test_get_request_skips_idempotency(self):
        """GET requests should pass through without requiring X-Idempotency-Key."""
        app = _create_test_app()

        mock_redis = AsyncMock()
        mock_redis.get = AsyncMock(return_value=None)
        mock_redis.aclose = AsyncMock()

        with patch("book_service.middleware.idempotency.aioredis.from_url", return_value=mock_redis):
            client = TestClient(app)
            headers = _get_auth_header()
            response = client.get("/api/v1/books", headers=headers)

        assert response.status_code == 200
        # Redis should not have been called
        mock_redis.get.assert_not_called()


class TestIdempotencyMiddlewareKeyValidation:
    """Tests for X-Idempotency-Key header validation."""

    def test_missing_key_returns_400(self):
        """POST without X-Idempotency-Key should return 400."""
        app = _create_test_app()
        client = TestClient(app)
        headers = _get_auth_header()
        response = client.post("/api/v1/books", headers=headers)

        assert response.status_code == 400
        body = response.json()
        assert body["error"]["code"] == "BAD_REQUEST"
        assert "X-Idempotency-Key" in body["error"]["message"]

    def test_empty_key_returns_400(self):
        """POST with an empty X-Idempotency-Key should return 400."""
        app = _create_test_app()
        client = TestClient(app)
        headers = {**_get_auth_header(), "X-Idempotency-Key": ""}
        response = client.post("/api/v1/books", headers=headers)

        assert response.status_code == 400

    def test_key_too_long_returns_400(self):
        """POST with X-Idempotency-Key > 128 chars should return 400."""
        app = _create_test_app()
        client = TestClient(app)
        long_key = "a" * 129
        headers = {**_get_auth_header(), "X-Idempotency-Key": long_key}
        response = client.post("/api/v1/books", headers=headers)

        assert response.status_code == 400

    def test_valid_key_length_1_accepted(self):
        """POST with a single-character key should be accepted."""
        app = _create_test_app()

        mock_redis = AsyncMock()
        mock_redis.get = AsyncMock(return_value=None)
        mock_redis.set = AsyncMock(return_value=True)
        mock_redis.delete = AsyncMock()
        mock_redis.aclose = AsyncMock()

        with patch("book_service.middleware.idempotency.aioredis.from_url", return_value=mock_redis):
            client = TestClient(app)
            headers = {**_get_auth_header(), "X-Idempotency-Key": "x"}
            response = client.post("/api/v1/books", headers=headers)

        assert response.status_code == 200

    def test_valid_key_length_128_accepted(self):
        """POST with a 128-character key should be accepted."""
        app = _create_test_app()

        mock_redis = AsyncMock()
        mock_redis.get = AsyncMock(return_value=None)
        mock_redis.set = AsyncMock(return_value=True)
        mock_redis.delete = AsyncMock()
        mock_redis.aclose = AsyncMock()

        with patch("book_service.middleware.idempotency.aioredis.from_url", return_value=mock_redis):
            client = TestClient(app)
            headers = {**_get_auth_header(), "X-Idempotency-Key": "k" * 128}
            response = client.post("/api/v1/books", headers=headers)

        assert response.status_code == 200


class TestIdempotencyMiddlewareCachedResponse:
    """Tests for cached response handling."""

    def test_cached_response_returned(self):
        """When a cached response exists, it should be returned directly."""
        app = _create_test_app()

        cached_data = json.dumps({
            "method": "POST",
            "path": "/api/v1/books",
            "status_code": 201,
            "body": '{"id": "book-1", "title": "Cached Book"}',
        })

        mock_redis = AsyncMock()
        mock_redis.get = AsyncMock(return_value=cached_data)
        mock_redis.delete = AsyncMock()
        mock_redis.aclose = AsyncMock()

        with patch("book_service.middleware.idempotency.aioredis.from_url", return_value=mock_redis):
            client = TestClient(app)
            headers = {**_get_auth_header(), "X-Idempotency-Key": "key-1"}
            response = client.post("/api/v1/books", headers=headers)

        assert response.status_code == 201
        assert response.json() == {"id": "book-1", "title": "Cached Book"}

    def test_method_mismatch_returns_422(self):
        """When cached entry has different method, should return 422."""
        app = _create_test_app()

        cached_data = json.dumps({
            "method": "POST",
            "path": "/api/v1/books",
            "status_code": 201,
            "body": '{"id": "book-1"}',
        })

        mock_redis = AsyncMock()
        mock_redis.get = AsyncMock(return_value=cached_data)
        mock_redis.delete = AsyncMock()
        mock_redis.aclose = AsyncMock()

        with patch("book_service.middleware.idempotency.aioredis.from_url", return_value=mock_redis):
            client = TestClient(app)
            headers = {**_get_auth_header(), "X-Idempotency-Key": "key-1"}
            response = client.put("/api/v1/books/1", headers=headers)

        assert response.status_code == 422
        body = response.json()
        assert body["error"]["code"] == "UNPROCESSABLE_ENTITY"

    def test_path_mismatch_returns_422(self):
        """When cached entry has different path, should return 422."""
        app = _create_test_app()

        cached_data = json.dumps({
            "method": "PUT",
            "path": "/api/v1/books/999",
            "status_code": 200,
            "body": '{"id": "book-999"}',
        })

        mock_redis = AsyncMock()
        mock_redis.get = AsyncMock(return_value=cached_data)
        mock_redis.delete = AsyncMock()
        mock_redis.aclose = AsyncMock()

        with patch("book_service.middleware.idempotency.aioredis.from_url", return_value=mock_redis):
            client = TestClient(app)
            headers = {**_get_auth_header(), "X-Idempotency-Key": "key-1"}
            response = client.put("/api/v1/books/1", headers=headers)

        assert response.status_code == 422


class TestIdempotencyMiddlewareInFlightLock:
    """Tests for in-flight request lock handling."""

    def test_in_flight_returns_409(self):
        """When another request with the same key is in-flight, return 409."""
        app = _create_test_app()

        mock_redis = AsyncMock()
        mock_redis.get = AsyncMock(return_value=None)
        # set with nx=True returns False when key already exists (lock not acquired)
        mock_redis.set = AsyncMock(return_value=False)
        mock_redis.delete = AsyncMock()
        mock_redis.aclose = AsyncMock()

        with patch("book_service.middleware.idempotency.aioredis.from_url", return_value=mock_redis):
            client = TestClient(app)
            headers = {**_get_auth_header(), "X-Idempotency-Key": "inflight-key"}
            response = client.post("/api/v1/books", headers=headers)

        assert response.status_code == 409
        body = response.json()
        assert body["error"]["code"] == "CONFLICT"


class TestIdempotencyMiddlewareRedisUnavailable:
    """Tests for Redis unavailability handling."""

    def test_redis_unavailable_returns_503(self):
        """When Redis is unavailable, should return 503."""
        app = _create_test_app()

        import redis.asyncio as aioredis

        with patch(
            "book_service.middleware.idempotency.aioredis.from_url",
            side_effect=aioredis.ConnectionError("Connection refused"),
        ):
            client = TestClient(app)
            headers = {**_get_auth_header(), "X-Idempotency-Key": "key-1"}
            response = client.post("/api/v1/books", headers=headers)

        assert response.status_code == 503
        body = response.json()
        assert body["error"]["code"] == "SERVICE_UNAVAILABLE"


class TestIdempotencyMiddlewareNoAuth:
    """Tests for requests without valid auth context."""

    def test_no_auth_header_passes_through(self):
        """Without a valid JWT, request should pass through to downstream auth."""
        app = _create_test_app()
        client = TestClient(app, raise_server_exceptions=False)
        headers = {"X-Idempotency-Key": "key-1"}
        # Without Bearer token, middleware passes through
        # The endpoint itself doesn't require auth in our test app, so it succeeds
        response = client.post("/api/v1/books", headers=headers)
        assert response.status_code == 200

    def test_invalid_token_passes_through(self):
        """With an invalid JWT token, request should pass through."""
        app = _create_test_app()
        client = TestClient(app, raise_server_exceptions=False)
        headers = {
            "Authorization": "Bearer invalid.token.here",
            "X-Idempotency-Key": "key-1",
        }
        response = client.post("/api/v1/books", headers=headers)
        assert response.status_code == 200


class TestIdempotencyMiddlewareUserScoping:
    """Tests for user-scoped idempotency keys."""

    def test_cache_key_scoped_by_user(self):
        """The Redis cache key should be scoped by user_id."""
        app = _create_test_app()

        mock_redis = AsyncMock()
        mock_redis.get = AsyncMock(return_value=None)
        mock_redis.set = AsyncMock(return_value=True)
        mock_redis.delete = AsyncMock()
        mock_redis.aclose = AsyncMock()

        with patch("book_service.middleware.idempotency.aioredis.from_url", return_value=mock_redis):
            client = TestClient(app)
            headers = {**_get_auth_header(user_id="user-abc"), "X-Idempotency-Key": "my-key"}
            client.post("/api/v1/books", headers=headers)

        # Verify the cache key includes the user_id
        mock_redis.get.assert_called_once_with("idempotency:user-abc:my-key")
