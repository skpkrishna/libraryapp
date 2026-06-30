"""Unit tests for the request logging middleware."""

import logging

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from book_service.middleware.request_logging import RequestLoggingMiddleware


def _create_test_app() -> FastAPI:
    """Create a minimal FastAPI app with request logging middleware."""
    app = FastAPI()
    app.add_middleware(RequestLoggingMiddleware)

    @app.get("/api/v1/books")
    async def list_books():
        return [{"id": "book-1"}]

    @app.post("/api/v1/books")
    async def create_book():
        return {"id": "book-2", "title": "New Book"}

    @app.get("/api/v1/search")
    async def search_books():
        return []

    return app


class TestRequestLoggingMiddlewareRequestLog:
    """Tests that request details are logged correctly."""

    def test_logs_method_on_request(self, caplog):
        """Request log should contain the HTTP method."""
        app = _create_test_app()
        client = TestClient(app)

        with caplog.at_level(logging.INFO):
            client.get("/api/v1/books")

        request_logs = [r for r in caplog.records if r.message == "Request started"]
        assert len(request_logs) == 1
        assert request_logs[0].method == "GET"

    def test_logs_path_on_request(self, caplog):
        """Request log should contain the request path."""
        app = _create_test_app()
        client = TestClient(app)

        with caplog.at_level(logging.INFO):
            client.post("/api/v1/books")

        request_logs = [r for r in caplog.records if r.message == "Request started"]
        assert len(request_logs) == 1
        assert request_logs[0].path == "/api/v1/books"

    def test_logs_query_params_on_request(self, caplog):
        """Request log should contain query parameters as a string."""
        app = _create_test_app()
        client = TestClient(app)

        with caplog.at_level(logging.INFO):
            client.get("/api/v1/search?title=python&author=guido")

        request_logs = [r for r in caplog.records if r.message == "Request started"]
        assert len(request_logs) == 1
        assert "title=python" in request_logs[0].query_params
        assert "author=guido" in request_logs[0].query_params

    def test_logs_empty_query_params(self, caplog):
        """Request log should contain empty string for no query params."""
        app = _create_test_app()
        client = TestClient(app)

        with caplog.at_level(logging.INFO):
            client.get("/api/v1/books")

        request_logs = [r for r in caplog.records if r.message == "Request started"]
        assert len(request_logs) == 1
        assert request_logs[0].query_params == ""

    def test_logs_client_ip_on_request(self, caplog):
        """Request log should contain the client IP address."""
        app = _create_test_app()
        client = TestClient(app)

        with caplog.at_level(logging.INFO):
            client.get("/api/v1/books")

        request_logs = [r for r in caplog.records if r.message == "Request started"]
        assert len(request_logs) == 1
        # TestClient uses testclient as the host
        assert request_logs[0].client_ip is not None

    def test_logs_at_info_level(self, caplog):
        """Request log should be at INFO level."""
        app = _create_test_app()
        client = TestClient(app)

        with caplog.at_level(logging.INFO):
            client.get("/api/v1/books")

        request_logs = [r for r in caplog.records if r.message == "Request started"]
        assert len(request_logs) == 1
        assert request_logs[0].levelno == logging.INFO


class TestRequestLoggingMiddlewareResponseLog:
    """Tests that response details are logged correctly."""

    def test_logs_status_code_on_response(self, caplog):
        """Response log should contain the HTTP status code."""
        app = _create_test_app()
        client = TestClient(app)

        with caplog.at_level(logging.INFO):
            client.get("/api/v1/books")

        response_logs = [r for r in caplog.records if r.message == "Request completed"]
        assert len(response_logs) == 1
        assert response_logs[0].status_code == 200

    def test_logs_duration_ms_on_response(self, caplog):
        """Response log should contain the duration in milliseconds."""
        app = _create_test_app()
        client = TestClient(app)

        with caplog.at_level(logging.INFO):
            client.get("/api/v1/books")

        response_logs = [r for r in caplog.records if r.message == "Request completed"]
        assert len(response_logs) == 1
        assert response_logs[0].duration_ms >= 0

    def test_response_log_at_info_level(self, caplog):
        """Response log should be at INFO level."""
        app = _create_test_app()
        client = TestClient(app)

        with caplog.at_level(logging.INFO):
            client.get("/api/v1/books")

        response_logs = [r for r in caplog.records if r.message == "Request completed"]
        assert len(response_logs) == 1
        assert response_logs[0].levelno == logging.INFO

    def test_logs_non_200_status_code(self, caplog):
        """Response log should correctly log non-200 status codes."""
        app = _create_test_app()
        client = TestClient(app)

        with caplog.at_level(logging.INFO):
            # Request a path that doesn't exist
            client.get("/api/v1/nonexistent")

        response_logs = [r for r in caplog.records if r.message == "Request completed"]
        assert len(response_logs) == 1
        assert response_logs[0].status_code == 404


class TestRequestLoggingMiddlewareBodyExclusion:
    """Tests that request/response bodies are NOT logged."""

    def test_does_not_log_request_body(self, caplog):
        """No log entry should contain request body content."""
        app = _create_test_app()
        client = TestClient(app)

        secret_body = '{"secret": "super_secret_password_12345"}'

        with caplog.at_level(logging.INFO):
            client.post("/api/v1/books", content=secret_body)

        for record in caplog.records:
            log_text = record.getMessage()
            assert "super_secret_password_12345" not in log_text
            # Check extra attributes don't contain the body
            if hasattr(record, "body"):
                assert False, "Log record should not have a 'body' attribute"

    def test_does_not_log_response_body(self, caplog):
        """No log entry should contain response body content."""
        app = _create_test_app()
        client = TestClient(app)

        with caplog.at_level(logging.INFO):
            response = client.get("/api/v1/books")

        response_body = response.text
        for record in caplog.records:
            log_text = record.getMessage()
            # The response body contains "book-1", make sure it's not in logs
            assert "book-1" not in log_text
