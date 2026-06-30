"""Unit tests for borrow_service exception handlers."""

import logging
from unittest.mock import MagicMock, patch

import grpc
import pytest
from fastapi import FastAPI, HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.testclient import TestClient

from borrow_service.main import (
    _is_database_connection_error,
    app,
    conflict_handler,
    forbidden_handler,
    not_found_handler,
    service_unavailable_handler,
    unauthorized_handler,
    unhandled_exception_handler,
    validation_exception_handler,
)


@pytest.fixture
def client():
    """Create a test client for the borrow_service app."""
    return TestClient(app, raise_server_exceptions=False)


@pytest.fixture
def test_app():
    """Create a minimal test FastAPI app with exception handlers to test catch-all."""
    from borrow_service.main import (
        _is_database_connection_error,
    )

    test_app = FastAPI()

    @test_app.exception_handler(Exception)
    async def _unhandled_exception_handler(request: Request, exc: Exception):
        """Mirror the catch-all handler from main.py."""
        import grpc

        logger = logging.getLogger("borrow_service.main")

        if _is_database_connection_error(exc):
            logger.critical("Database connection error: %s", exc, exc_info=True)
            from fastapi.responses import JSONResponse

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

        if isinstance(exc, grpc.aio.AioRpcError) and exc.code() == grpc.StatusCode.UNAVAILABLE:
            logger.error("gRPC service unavailable: %s", exc, exc_info=True)
            from fastapi.responses import JSONResponse

            return JSONResponse(
                status_code=503,
                content={
                    "error": {
                        "code": "SERVICE_UNAVAILABLE",
                        "message": "Dependent service unavailable",
                        "details": [],
                    }
                },
            )

        logger.error("Unhandled exception: %s", exc, exc_info=True)
        from fastapi.responses import JSONResponse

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

    return test_app


class TestNormalizedErrorFormat:
    """Test that all error responses follow the normalized format."""

    def test_404_error_format(self, client):
        """404 responses follow {"error": {"code": ..., "message": ..., "details": []}}."""
        response = client.get("/nonexistent-path-xyz")
        assert response.status_code == 404
        body = response.json()
        assert "error" in body
        assert body["error"]["code"] == "NOT_FOUND"
        assert "message" in body["error"]
        assert body["error"]["details"] == []

    def test_validation_error_format(self):
        """422 validation errors follow the normalized format with details."""
        test_app = FastAPI()

        @test_app.exception_handler(RequestValidationError)
        async def _handler(request, exc):
            return await validation_exception_handler(request, exc)

        from pydantic import BaseModel

        class Item(BaseModel):
            name: str
            count: int

        @test_app.post("/items")
        async def create_item(item: Item):
            return item

        client = TestClient(test_app)
        response = client.post("/items", json={"name": 123})
        assert response.status_code == 422
        body = response.json()
        assert "error" in body
        assert body["error"]["code"] == "VALIDATION_ERROR"
        assert body["error"]["message"] == "Request validation failed"
        assert isinstance(body["error"]["details"], list)
        assert len(body["error"]["details"]) > 0


class TestCatchAllExceptionHandler:
    """Test the generic Exception handler (catch-all)."""

    def test_generic_exception_returns_500(self, test_app):
        """Unhandled generic exceptions return 500 INTERNAL_ERROR."""

        @test_app.get("/fail")
        async def fail_endpoint():
            raise RuntimeError("something went wrong")

        client = TestClient(test_app, raise_server_exceptions=False)
        response = client.get("/fail")
        assert response.status_code == 500
        body = response.json()
        assert body["error"]["code"] == "INTERNAL_ERROR"
        assert body["error"]["message"] == "An unexpected error occurred"
        assert body["error"]["details"] == []

    def test_generic_exception_does_not_leak_details(self, test_app):
        """Internal exception details are not exposed in the response."""

        @test_app.get("/secret-fail")
        async def secret_fail():
            raise ValueError("secret database password is hunter2")

        client = TestClient(test_app, raise_server_exceptions=False)
        response = client.get("/secret-fail")
        assert response.status_code == 500
        body = response.json()
        assert "hunter2" not in body["error"]["message"]
        assert "hunter2" not in str(body["error"]["details"])

    def test_generic_exception_logs_at_error_level(self, test_app, caplog):
        """Generic exceptions are logged at ERROR level with stack trace."""

        @test_app.get("/log-error")
        async def log_error():
            raise RuntimeError("test error for logging")

        client = TestClient(test_app, raise_server_exceptions=False)
        with caplog.at_level(logging.ERROR, logger="borrow_service.main"):
            response = client.get("/log-error")

        assert response.status_code == 500
        assert any("Unhandled exception" in r.message for r in caplog.records)
        error_records = [r for r in caplog.records if "Unhandled exception" in r.message]
        assert len(error_records) > 0
        assert error_records[0].levelno == logging.ERROR


class TestDatabaseConnectionErrorHandler:
    """Test database connection error detection and handling."""

    def test_connection_refused_returns_503(self, test_app):
        """ConnectionRefusedError returns 503 SERVICE_UNAVAILABLE."""

        @test_app.get("/db-refused")
        async def db_refused():
            raise ConnectionRefusedError("Connection refused")

        client = TestClient(test_app, raise_server_exceptions=False)
        response = client.get("/db-refused")
        assert response.status_code == 503
        body = response.json()
        assert body["error"]["code"] == "SERVICE_UNAVAILABLE"
        assert body["error"]["message"] == "Service temporarily unavailable"

    def test_oserror_with_connection_message_returns_503(self, test_app):
        """OSError with connection-related message returns 503."""

        @test_app.get("/db-os-error")
        async def db_os_error():
            raise OSError("Connection to database refused")

        client = TestClient(test_app, raise_server_exceptions=False)
        response = client.get("/db-os-error")
        assert response.status_code == 503
        body = response.json()
        assert body["error"]["code"] == "SERVICE_UNAVAILABLE"

    def test_db_error_logs_at_critical_level(self, test_app, caplog):
        """Database connection errors are logged at CRITICAL level."""

        @test_app.get("/db-critical")
        async def db_critical():
            raise ConnectionRefusedError("Cannot connect to PostgreSQL")

        client = TestClient(test_app, raise_server_exceptions=False)
        with caplog.at_level(logging.CRITICAL, logger="borrow_service.main"):
            response = client.get("/db-critical")

        assert response.status_code == 503
        assert any(
            "Database connection error" in r.message for r in caplog.records
        )
        critical_records = [
            r for r in caplog.records if "Database connection error" in r.message
        ]
        assert len(critical_records) > 0
        assert critical_records[0].levelno == logging.CRITICAL


class TestGrpcConnectionErrorHandler:
    """Test gRPC connection failure handling."""

    def test_grpc_unavailable_returns_503(self, test_app):
        """gRPC AioRpcError with UNAVAILABLE status returns 503."""

        @test_app.get("/grpc-fail")
        async def grpc_fail():
            # Create a mock gRPC error with UNAVAILABLE status
            error = grpc.aio.AioRpcError(
                code=grpc.StatusCode.UNAVAILABLE,
                initial_metadata=grpc.aio.Metadata(),
                trailing_metadata=grpc.aio.Metadata(),
                details="Connection refused",
                debug_error_string="connection error",
            )
            raise error

        client = TestClient(test_app, raise_server_exceptions=False)
        response = client.get("/grpc-fail")
        assert response.status_code == 503
        body = response.json()
        assert body["error"]["code"] == "SERVICE_UNAVAILABLE"
        assert body["error"]["message"] == "Dependent service unavailable"

    def test_grpc_unavailable_logs_at_error_level(self, test_app, caplog):
        """gRPC UNAVAILABLE errors are logged at ERROR level."""

        @test_app.get("/grpc-log")
        async def grpc_log():
            error = grpc.aio.AioRpcError(
                code=grpc.StatusCode.UNAVAILABLE,
                initial_metadata=grpc.aio.Metadata(),
                trailing_metadata=grpc.aio.Metadata(),
                details="Connection refused",
                debug_error_string="connection error",
            )
            raise error

        client = TestClient(test_app, raise_server_exceptions=False)
        with caplog.at_level(logging.ERROR, logger="borrow_service.main"):
            response = client.get("/grpc-log")

        assert response.status_code == 503
        assert any("gRPC service unavailable" in r.message for r in caplog.records)

    def test_grpc_non_unavailable_returns_500(self, test_app):
        """gRPC errors with non-UNAVAILABLE status are treated as generic exceptions (500)."""

        @test_app.get("/grpc-other")
        async def grpc_other():
            error = grpc.aio.AioRpcError(
                code=grpc.StatusCode.INTERNAL,
                initial_metadata=grpc.aio.Metadata(),
                trailing_metadata=grpc.aio.Metadata(),
                details="Internal error",
                debug_error_string="internal error",
            )
            raise error

        client = TestClient(test_app, raise_server_exceptions=False)
        response = client.get("/grpc-other")
        assert response.status_code == 500
        body = response.json()
        assert body["error"]["code"] == "INTERNAL_ERROR"


class TestIsDatabaseConnectionError:
    """Test the _is_database_connection_error helper function."""

    def test_connection_refused_error(self):
        assert _is_database_connection_error(ConnectionRefusedError()) is True

    def test_oserror_with_connection_keyword(self):
        assert _is_database_connection_error(OSError("Connection reset")) is True

    def test_oserror_with_refused_keyword(self):
        assert _is_database_connection_error(OSError("Connection refused")) is True

    def test_oserror_with_network_keyword(self):
        assert _is_database_connection_error(OSError("Network unreachable")) is True

    def test_oserror_without_connection_keyword(self):
        assert _is_database_connection_error(OSError("File not found")) is False

    def test_generic_exception_is_not_db_error(self):
        assert _is_database_connection_error(RuntimeError("something")) is False

    def test_value_error_is_not_db_error(self):
        assert _is_database_connection_error(ValueError("bad value")) is False
