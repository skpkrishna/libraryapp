"""Unit tests for the RequestLoggingMiddleware in borrow_service."""

import logging

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from borrow_service.middleware.request_logging import RequestLoggingMiddleware


@pytest.fixture
def app_with_middleware():
    """Create a test FastAPI app with the request logging middleware."""
    app = FastAPI()
    app.add_middleware(RequestLoggingMiddleware)

    @app.get("/test")
    async def test_endpoint():
        return {"status": "ok"}

    @app.post("/submit")
    async def submit_endpoint():
        return {"submitted": True}

    @app.get("/error")
    async def error_endpoint():
        from fastapi import HTTPException

        raise HTTPException(status_code=500, detail="test error")

    return app


@pytest.fixture
def client(app_with_middleware):
    """Create a test client for the app with request logging middleware."""
    return TestClient(app_with_middleware, raise_server_exceptions=False)


def test_logs_request_method_and_path(client, caplog):
    """Middleware logs the HTTP method and path at INFO level on request."""
    with caplog.at_level(logging.INFO):
        client.get("/test")

    request_log = next(
        (r for r in caplog.records if r.message == "Request received"), None
    )
    assert request_log is not None
    assert request_log.method == "GET"
    assert request_log.path == "/test"


def test_logs_query_params(client, caplog):
    """Middleware logs query parameters when present."""
    with caplog.at_level(logging.INFO):
        client.get("/test?page=1&size=10")

    request_log = next(
        (r for r in caplog.records if r.message == "Request received"), None
    )
    assert request_log is not None
    assert "page=1" in request_log.query_params
    assert "size=10" in request_log.query_params


def test_logs_empty_query_params(client, caplog):
    """Middleware logs empty string for query_params when none are provided."""
    with caplog.at_level(logging.INFO):
        client.get("/test")

    request_log = next(
        (r for r in caplog.records if r.message == "Request received"), None
    )
    assert request_log is not None
    assert request_log.query_params == ""


def test_logs_client_ip(client, caplog):
    """Middleware logs the client IP address."""
    with caplog.at_level(logging.INFO):
        client.get("/test")

    request_log = next(
        (r for r in caplog.records if r.message == "Request received"), None
    )
    assert request_log is not None
    # TestClient uses testclient as host
    assert request_log.client_ip is not None
    assert request_log.client_ip != ""


def test_logs_response_status_code(client, caplog):
    """Middleware logs the response status code at INFO level."""
    with caplog.at_level(logging.INFO):
        client.get("/test")

    response_log = next(
        (r for r in caplog.records if r.message == "Response sent"), None
    )
    assert response_log is not None
    assert response_log.status_code == 200


def test_logs_response_duration_ms(client, caplog):
    """Middleware logs the response duration in milliseconds."""
    with caplog.at_level(logging.INFO):
        client.get("/test")

    response_log = next(
        (r for r in caplog.records if r.message == "Response sent"), None
    )
    assert response_log is not None
    assert hasattr(response_log, "duration_ms")
    assert response_log.duration_ms >= 0


def test_logs_post_method(client, caplog):
    """Middleware correctly logs POST method."""
    with caplog.at_level(logging.INFO):
        client.post("/submit")

    request_log = next(
        (r for r in caplog.records if r.message == "Request received"), None
    )
    assert request_log is not None
    assert request_log.method == "POST"
    assert request_log.path == "/submit"


def test_logs_error_responses(client, caplog):
    """Middleware logs status code even for error responses."""
    with caplog.at_level(logging.INFO):
        client.get("/error")

    response_log = next(
        (r for r in caplog.records if r.message == "Response sent"), None
    )
    assert response_log is not None
    assert response_log.status_code == 500


def test_does_not_log_request_body(client, caplog):
    """Middleware does NOT log request bodies."""
    with caplog.at_level(logging.INFO):
        client.post("/submit", json={"secret": "password123"})

    for record in caplog.records:
        record_text = record.getMessage()
        assert "password123" not in record_text
        # Check no body-related attributes
        assert not hasattr(record, "body")
        assert not hasattr(record, "request_body")


def test_does_not_log_response_body(client, caplog):
    """Middleware does NOT log response bodies."""
    with caplog.at_level(logging.INFO):
        response = client.get("/test")

    # Ensure the response body content is not in any log record
    for record in caplog.records:
        record_text = record.getMessage()
        assert "ok" not in record_text or record.message in (
            "Request received",
            "Response sent",
        )
        assert not hasattr(record, "response_body")


def test_request_at_info_level(client, caplog):
    """Request log is emitted at INFO level."""
    with caplog.at_level(logging.INFO):
        client.get("/test")

    request_log = next(
        (r for r in caplog.records if r.message == "Request received"), None
    )
    assert request_log is not None
    assert request_log.levelno == logging.INFO


def test_response_at_info_level(client, caplog):
    """Response log is emitted at INFO level."""
    with caplog.at_level(logging.INFO):
        client.get("/test")

    response_log = next(
        (r for r in caplog.records if r.message == "Response sent"), None
    )
    assert response_log is not None
    assert response_log.levelno == logging.INFO
