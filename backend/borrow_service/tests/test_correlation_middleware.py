"""Unit tests for the RequestCorrelationMiddleware in borrow_service."""

import uuid

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from borrow_service.correlation import request_id_ctx
from borrow_service.middleware.correlation import RequestCorrelationMiddleware


@pytest.fixture
def app_with_middleware():
    """Create a test FastAPI app with the correlation middleware."""
    app = FastAPI()
    app.add_middleware(RequestCorrelationMiddleware)

    @app.get("/test")
    async def test_endpoint():
        # Return the current request_id from context
        return {"request_id": request_id_ctx.get()}

    return app


@pytest.fixture
def client(app_with_middleware):
    """Create a test client for the app with correlation middleware."""
    return TestClient(app_with_middleware)


def test_generates_uuid_when_no_header(client):
    """When no X-Request-ID header is provided, middleware generates a UUID v4."""
    response = client.get("/test")
    assert response.status_code == 200

    # Response should have X-Request-ID header
    request_id = response.headers.get("X-Request-ID")
    assert request_id is not None

    # Should be a valid UUID v4
    parsed = uuid.UUID(request_id, version=4)
    assert str(parsed) == request_id


def test_uses_provided_header_value(client):
    """When X-Request-ID header is provided, middleware uses that value."""
    custom_id = "my-custom-request-id-123"
    response = client.get("/test", headers={"X-Request-ID": custom_id})
    assert response.status_code == 200

    # Response header should match the provided value
    assert response.headers.get("X-Request-ID") == custom_id

    # Endpoint should see the same value in context
    assert response.json()["request_id"] == custom_id


def test_generates_uuid_for_empty_header(client):
    """When X-Request-ID header is empty, middleware generates a UUID v4."""
    response = client.get("/test", headers={"X-Request-ID": ""})
    assert response.status_code == 200

    request_id = response.headers.get("X-Request-ID")
    assert request_id is not None
    assert request_id != ""

    # Should be a valid UUID v4
    parsed = uuid.UUID(request_id, version=4)
    assert str(parsed) == request_id


def test_sets_context_variable(client):
    """Middleware sets the request_id_ctx context variable for the request scope."""
    custom_id = "context-test-id-456"
    response = client.get("/test", headers={"X-Request-ID": custom_id})
    assert response.status_code == 200

    # The endpoint reads from context and returns it
    assert response.json()["request_id"] == custom_id


def test_resets_context_after_request(client):
    """After request completes, context variable is reset to default."""
    response = client.get("/test", headers={"X-Request-ID": "temp-id"})
    assert response.status_code == 200

    # After the request, the context should be reset to default
    assert request_id_ctx.get() == ""


def test_response_header_present_on_all_status_codes():
    """X-Request-ID header should be in response even when endpoint returns errors."""
    app = FastAPI()
    app.add_middleware(RequestCorrelationMiddleware)

    @app.get("/error")
    async def error_endpoint():
        from fastapi import HTTPException

        raise HTTPException(status_code=500, detail="test error")

    client = TestClient(app, raise_server_exceptions=False)
    response = client.get("/error")

    # Even on error, the X-Request-ID should be present
    assert response.headers.get("X-Request-ID") is not None


def test_uuid_header_passthrough(client):
    """When a valid UUID is passed as X-Request-ID, it passes through unchanged."""
    valid_uuid = str(uuid.uuid4())
    response = client.get("/test", headers={"X-Request-ID": valid_uuid})
    assert response.status_code == 200
    assert response.headers.get("X-Request-ID") == valid_uuid
    assert response.json()["request_id"] == valid_uuid
