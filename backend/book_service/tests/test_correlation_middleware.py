"""Unit tests for the request correlation middleware."""

import uuid

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from book_service.correlation import request_id_ctx
from book_service.middleware.correlation import RequestCorrelationMiddleware


def _create_test_app() -> FastAPI:
    """Create a minimal FastAPI app with correlation middleware for testing."""
    app = FastAPI()
    app.add_middleware(RequestCorrelationMiddleware)

    @app.get("/test")
    async def test_endpoint():
        # Return the current request_id from context variable
        return {"request_id": request_id_ctx.get()}

    return app


class TestRequestCorrelationMiddlewareHeaderExtraction:
    """Tests for X-Request-ID header extraction from incoming requests."""

    def test_uses_provided_request_id(self):
        """When X-Request-ID header is present, it should be used as-is."""
        app = _create_test_app()
        client = TestClient(app)
        custom_id = "my-custom-request-id-123"

        response = client.get("/test", headers={"X-Request-ID": custom_id})

        assert response.status_code == 200
        assert response.json()["request_id"] == custom_id

    def test_preserves_uuid_format_request_id(self):
        """When X-Request-ID is a UUID, it should be preserved exactly."""
        app = _create_test_app()
        client = TestClient(app)
        uuid_id = str(uuid.uuid4())

        response = client.get("/test", headers={"X-Request-ID": uuid_id})

        assert response.status_code == 200
        assert response.json()["request_id"] == uuid_id

    def test_preserves_arbitrary_string_request_id(self):
        """When X-Request-ID is an arbitrary string, it should be preserved."""
        app = _create_test_app()
        client = TestClient(app)
        arbitrary_id = "trace-abc-def-456"

        response = client.get("/test", headers={"X-Request-ID": arbitrary_id})

        assert response.status_code == 200
        assert response.json()["request_id"] == arbitrary_id


class TestRequestCorrelationMiddlewareGeneration:
    """Tests for UUID v4 generation when no request ID is provided."""

    def test_generates_uuid_when_header_missing(self):
        """When X-Request-ID header is absent, a UUID v4 should be generated."""
        app = _create_test_app()
        client = TestClient(app)

        response = client.get("/test")

        assert response.status_code == 200
        generated_id = response.json()["request_id"]
        # Verify it's a valid UUID v4
        parsed = uuid.UUID(generated_id, version=4)
        assert str(parsed) == generated_id

    def test_generates_unique_ids_per_request(self):
        """Each request without X-Request-ID should get a unique UUID."""
        app = _create_test_app()
        client = TestClient(app)

        response1 = client.get("/test")
        response2 = client.get("/test")

        id1 = response1.json()["request_id"]
        id2 = response2.json()["request_id"]
        assert id1 != id2

    def test_generates_uuid_when_header_empty(self):
        """When X-Request-ID header is an empty string, a UUID should be generated."""
        app = _create_test_app()
        client = TestClient(app)

        response = client.get("/test", headers={"X-Request-ID": ""})

        assert response.status_code == 200
        generated_id = response.json()["request_id"]
        # Should be a valid UUID since the empty header is treated as missing
        parsed = uuid.UUID(generated_id, version=4)
        assert str(parsed) == generated_id


class TestRequestCorrelationMiddlewareResponseHeader:
    """Tests for X-Request-ID in response headers."""

    def test_response_includes_provided_request_id(self):
        """Response should include the same X-Request-ID that was provided."""
        app = _create_test_app()
        client = TestClient(app)
        custom_id = "provided-id-789"

        response = client.get("/test", headers={"X-Request-ID": custom_id})

        assert response.headers["X-Request-ID"] == custom_id

    def test_response_includes_generated_request_id(self):
        """Response should include the generated X-Request-ID when none provided."""
        app = _create_test_app()
        client = TestClient(app)

        response = client.get("/test")

        response_id = response.headers["X-Request-ID"]
        # Should be a valid UUID
        uuid.UUID(response_id, version=4)
        # Should match what was stored in context
        assert response_id == response.json()["request_id"]

    def test_response_header_matches_context_variable(self):
        """The response header and context variable should always contain the same ID."""
        app = _create_test_app()
        client = TestClient(app)
        custom_id = "consistency-check-id"

        response = client.get("/test", headers={"X-Request-ID": custom_id})

        assert response.headers["X-Request-ID"] == response.json()["request_id"]


class TestRequestCorrelationMiddlewareContextVariable:
    """Tests for context variable lifecycle management."""

    def test_context_variable_set_during_request(self):
        """The request_id_ctx should be set during request processing."""
        app = _create_test_app()
        client = TestClient(app)
        custom_id = "context-test-id"

        response = client.get("/test", headers={"X-Request-ID": custom_id})

        # The endpoint reads request_id_ctx.get() and returns it
        assert response.json()["request_id"] == custom_id

    def test_context_variable_reset_after_request(self):
        """The request_id_ctx should be reset after request completes."""
        app = _create_test_app()
        client = TestClient(app)

        client.get("/test", headers={"X-Request-ID": "temp-id"})

        # After the request, the context variable should be back to default
        assert request_id_ctx.get() == ""
