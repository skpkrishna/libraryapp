"""Unit tests for global exception handlers in book_service main.py.

Tests verify:
- Unhandled exceptions return 500 with INTERNAL_ERROR and generic message
- Database connection errors (ConnectionRefusedError, OSError, asyncpg) return
  503 with SERVICE_UNAVAILABLE
- Error response follows schema: {"error": {"code": ..., "message": ..., "details": []}}
- User-facing messages never contain internal exception details
"""

import logging

import pytest
from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse
from fastapi.testclient import TestClient


def _create_test_app() -> FastAPI:
    """Create a minimal FastAPI app with the same exception handlers as book_service."""
    app = FastAPI()

    logger = logging.getLogger("book_service.test_exception_handlers")

    @app.exception_handler(Exception)
    async def unhandled_exception_handler(request: Request, exc: Exception):
        """Replicate the handler from main.py for isolated testing."""
        # Check for database connection errors
        if isinstance(exc, (ConnectionRefusedError, OSError)) or (
            hasattr(exc, "__module__")
            and "asyncpg" in getattr(exc, "__module__", "")
        ):
            logger.critical(
                "Database connection error: %s: %s",
                type(exc).__name__,
                exc,
                exc_info=True,
            )
            return JSONResponse(
                status_code=503,
                content={
                    "error": {
                        "code": "SERVICE_UNAVAILABLE",
                        "message": "Service temporarily unavailable",
                        "details": [],
                    }
                },
            )

        # Generic unhandled exception
        logger.error(
            "Unhandled exception: %s: %s",
            type(exc).__name__,
            exc,
            exc_info=True,
        )
        return JSONResponse(
            status_code=500,
            content={
                "error": {
                    "code": "INTERNAL_ERROR",
                    "message": "An unexpected error occurred",
                    "details": [],
                }
            },
        )

    @app.get("/raise-generic")
    async def raise_generic():
        raise RuntimeError("Something broke internally")

    @app.get("/raise-value-error")
    async def raise_value_error():
        raise ValueError("Invalid value: secret_data_123")

    @app.get("/raise-connection-refused")
    async def raise_connection_refused():
        raise ConnectionRefusedError("Connection refused to localhost:5432")

    @app.get("/raise-os-error")
    async def raise_os_error():
        raise OSError("Network unreachable")

    @app.get("/raise-asyncpg-error")
    async def raise_asyncpg_error():
        import asyncpg

        raise asyncpg.exceptions.ConnectionDoesNotExistError(
            "connection was closed"
        )

    @app.get("/raise-asyncpg-cannot-connect")
    async def raise_asyncpg_cannot_connect():
        import asyncpg

        raise asyncpg.exceptions.CannotConnectNowError(
            "the database system is starting up"
        )

    return app


class TestUnhandledExceptionHandler:
    """Tests for generic unhandled exception handling."""

    def test_returns_500_status_code(self):
        """Generic unhandled exceptions should return status code 500."""
        app = _create_test_app()
        client = TestClient(app, raise_server_exceptions=False)

        response = client.get("/raise-generic")

        assert response.status_code == 500

    def test_returns_internal_error_code(self):
        """Generic exceptions should return error code INTERNAL_ERROR."""
        app = _create_test_app()
        client = TestClient(app, raise_server_exceptions=False)

        response = client.get("/raise-generic")
        body = response.json()

        assert body["error"]["code"] == "INTERNAL_ERROR"

    def test_returns_generic_user_message(self):
        """User-facing message should be generic, not the exception message."""
        app = _create_test_app()
        client = TestClient(app, raise_server_exceptions=False)

        response = client.get("/raise-generic")
        body = response.json()

        assert body["error"]["message"] == "An unexpected error occurred"

    def test_does_not_leak_exception_details(self):
        """The response body must NOT contain internal exception details."""
        app = _create_test_app()
        client = TestClient(app, raise_server_exceptions=False)

        response = client.get("/raise-value-error")
        raw_body = response.text

        assert "secret_data_123" not in raw_body
        assert "Invalid value" not in raw_body

    def test_error_response_schema(self):
        """Error response must follow the schema with code, message, and details."""
        app = _create_test_app()
        client = TestClient(app, raise_server_exceptions=False)

        response = client.get("/raise-generic")
        body = response.json()

        assert "error" in body
        assert "code" in body["error"]
        assert "message" in body["error"]
        assert "details" in body["error"]
        assert isinstance(body["error"]["details"], list)
        assert body["error"]["details"] == []

    def test_logs_at_error_level(self, caplog):
        """Generic exceptions should be logged at ERROR level."""
        app = _create_test_app()
        client = TestClient(app, raise_server_exceptions=False)

        with caplog.at_level(logging.ERROR):
            client.get("/raise-generic")

        error_records = [
            r for r in caplog.records if r.levelno == logging.ERROR
        ]
        assert len(error_records) >= 1

    def test_logs_exception_type_and_message(self, caplog):
        """Logged message should include the exception type and message."""
        app = _create_test_app()
        client = TestClient(app, raise_server_exceptions=False)

        with caplog.at_level(logging.ERROR):
            client.get("/raise-generic")

        error_records = [
            r for r in caplog.records if r.levelno == logging.ERROR
        ]
        assert any("RuntimeError" in r.message for r in error_records)
        assert any("Something broke internally" in r.message for r in error_records)

    def test_logs_stack_trace(self, caplog):
        """Logged error should include stack trace (exc_info)."""
        app = _create_test_app()
        client = TestClient(app, raise_server_exceptions=False)

        with caplog.at_level(logging.ERROR):
            client.get("/raise-generic")

        error_records = [
            r for r in caplog.records if r.levelno == logging.ERROR
        ]
        # exc_info=True sets the exc_info attribute on the LogRecord
        assert any(r.exc_info is not None for r in error_records)


class TestDatabaseConnectionErrorHandler:
    """Tests for database connection error handling (503 responses)."""

    def test_connection_refused_returns_503(self):
        """ConnectionRefusedError should return 503."""
        app = _create_test_app()
        client = TestClient(app, raise_server_exceptions=False)

        response = client.get("/raise-connection-refused")

        assert response.status_code == 503

    def test_connection_refused_returns_service_unavailable_code(self):
        """ConnectionRefusedError should return SERVICE_UNAVAILABLE code."""
        app = _create_test_app()
        client = TestClient(app, raise_server_exceptions=False)

        response = client.get("/raise-connection-refused")
        body = response.json()

        assert body["error"]["code"] == "SERVICE_UNAVAILABLE"

    def test_connection_refused_returns_generic_message(self):
        """ConnectionRefusedError should return a generic user-facing message."""
        app = _create_test_app()
        client = TestClient(app, raise_server_exceptions=False)

        response = client.get("/raise-connection-refused")
        body = response.json()

        assert body["error"]["message"] == "Service temporarily unavailable"

    def test_connection_refused_does_not_leak_details(self):
        """ConnectionRefusedError response must NOT contain connection details."""
        app = _create_test_app()
        client = TestClient(app, raise_server_exceptions=False)

        response = client.get("/raise-connection-refused")
        raw_body = response.text

        assert "localhost:5432" not in raw_body
        assert "Connection refused" not in raw_body

    def test_os_error_returns_503(self):
        """OSError (network-related) should return 503."""
        app = _create_test_app()
        client = TestClient(app, raise_server_exceptions=False)

        response = client.get("/raise-os-error")

        assert response.status_code == 503

    def test_asyncpg_connection_does_not_exist_returns_503(self):
        """asyncpg ConnectionDoesNotExistError should return 503."""
        app = _create_test_app()
        client = TestClient(app, raise_server_exceptions=False)

        response = client.get("/raise-asyncpg-error")

        assert response.status_code == 503

    def test_asyncpg_cannot_connect_now_returns_503(self):
        """asyncpg CannotConnectNowError should return 503."""
        app = _create_test_app()
        client = TestClient(app, raise_server_exceptions=False)

        response = client.get("/raise-asyncpg-cannot-connect")

        assert response.status_code == 503

    def test_asyncpg_error_follows_response_schema(self):
        """asyncpg errors should follow the standard error response schema."""
        app = _create_test_app()
        client = TestClient(app, raise_server_exceptions=False)

        response = client.get("/raise-asyncpg-error")
        body = response.json()

        assert "error" in body
        assert body["error"]["code"] == "SERVICE_UNAVAILABLE"
        assert body["error"]["message"] == "Service temporarily unavailable"
        assert body["error"]["details"] == []

    def test_asyncpg_error_does_not_leak_details(self):
        """asyncpg error response must NOT contain internal DB details."""
        app = _create_test_app()
        client = TestClient(app, raise_server_exceptions=False)

        response = client.get("/raise-asyncpg-error")
        raw_body = response.text

        assert "connection was closed" not in raw_body

    def test_connection_refused_logs_at_critical_level(self, caplog):
        """Database connection errors should be logged at CRITICAL level."""
        app = _create_test_app()
        client = TestClient(app, raise_server_exceptions=False)

        with caplog.at_level(logging.CRITICAL):
            client.get("/raise-connection-refused")

        critical_records = [
            r for r in caplog.records if r.levelno == logging.CRITICAL
        ]
        assert len(critical_records) >= 1

    def test_asyncpg_error_logs_at_critical_level(self, caplog):
        """asyncpg connection errors should be logged at CRITICAL level."""
        app = _create_test_app()
        client = TestClient(app, raise_server_exceptions=False)

        with caplog.at_level(logging.CRITICAL):
            client.get("/raise-asyncpg-error")

        critical_records = [
            r for r in caplog.records if r.levelno == logging.CRITICAL
        ]
        assert len(critical_records) >= 1

    def test_critical_log_includes_exception_type(self, caplog):
        """CRITICAL log should include the exception type name."""
        app = _create_test_app()
        client = TestClient(app, raise_server_exceptions=False)

        with caplog.at_level(logging.CRITICAL):
            client.get("/raise-connection-refused")

        critical_records = [
            r for r in caplog.records if r.levelno == logging.CRITICAL
        ]
        assert any(
            "ConnectionRefusedError" in r.message for r in critical_records
        )

    def test_critical_log_includes_stack_trace(self, caplog):
        """CRITICAL log for DB errors should include stack trace."""
        app = _create_test_app()
        client = TestClient(app, raise_server_exceptions=False)

        with caplog.at_level(logging.CRITICAL):
            client.get("/raise-connection-refused")

        critical_records = [
            r for r in caplog.records if r.levelno == logging.CRITICAL
        ]
        assert any(r.exc_info is not None for r in critical_records)
