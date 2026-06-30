# Borrow Service - FastAPI application entry point

import logging
from contextlib import asynccontextmanager

import grpc
from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse

from borrow_service.config import get_settings
from borrow_service.logging_config import setup_logging
from borrow_service.middleware import RequestCorrelationMiddleware, RequestLoggingMiddleware

settings = get_settings()

# Configure structured JSON logging before app creation
setup_logging("borrow_service", settings.log_level)

logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Manage application lifespan: startup and shutdown resources."""
    # Startup: create gRPC client for Book Service communication
    from borrow_service.grpc_client.client import BookServiceClient

    app.state.grpc_client = BookServiceClient()
    yield
    # Shutdown: close gRPC client channel
    await app.state.grpc_client.close()


app = FastAPI(
    title="Library Borrow Service",
    description="Manages book borrowing operations for the library management system.",
    version="1.0.0",
    lifespan=lifespan,
)

# --- Register Middleware ---
# NOTE: Starlette executes middleware in REVERSE registration order.
# Last registered = outermost (runs first on request, last on response)

from fastapi.middleware.cors import CORSMiddleware
from borrow_service.middleware.idempotency import IdempotencyMiddleware

# Innermost first
app.add_middleware(
    IdempotencyMiddleware,
    redis_url=settings.valkey_url,
    ttl=settings.idempotency_ttl_seconds,
)
app.add_middleware(RequestLoggingMiddleware)
app.add_middleware(RequestCorrelationMiddleware)

# CORS outermost — must wrap everything including error responses
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:3000"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
    expose_headers=["X-Request-ID"],
)

# Register routers
from borrow_service.api.routes.borrows import router as borrows_router
from borrow_service.api.routes.members import router as members_router

app.include_router(borrows_router)
app.include_router(members_router)


# --- Consistent error response format (Requirement 10.6) ---


@app.exception_handler(RequestValidationError)
async def validation_exception_handler(
    request: Request, exc: RequestValidationError
) -> JSONResponse:
    """Return 422 validation errors in a consistent format with field details."""
    details = []
    for error in exc.errors():
        details.append(
            {
                "field": ".".join(str(loc) for loc in error["loc"] if loc != "body"),
                "message": error["msg"],
            }
        )
    return JSONResponse(
        status_code=422,
        content={
            "error": {
                "code": "VALIDATION_ERROR",
                "message": "Request validation failed",
                "details": details,
            }
        },
    )


@app.exception_handler(404)
async def not_found_handler(request: Request, exc) -> JSONResponse:
    """Return 404 in consistent error format."""
    detail = getattr(exc, "detail", "Resource not found")
    return JSONResponse(
        status_code=404,
        content={"error": {"code": "NOT_FOUND", "message": detail, "details": []}},
    )


@app.exception_handler(409)
async def conflict_handler(request: Request, exc) -> JSONResponse:
    """Return 409 in consistent error format."""
    detail = getattr(exc, "detail", "Conflict")
    return JSONResponse(
        status_code=409,
        content={"error": {"code": "CONFLICT", "message": detail, "details": []}},
    )


@app.exception_handler(401)
async def unauthorized_handler(request: Request, exc) -> JSONResponse:
    """Return 401 in consistent error format."""
    detail = getattr(exc, "detail", "Unauthorized")
    return JSONResponse(
        status_code=401,
        content={"error": {"code": "UNAUTHORIZED", "message": detail, "details": []}},
    )


@app.exception_handler(403)
async def forbidden_handler(request: Request, exc) -> JSONResponse:
    """Return 403 in consistent error format."""
    detail = getattr(exc, "detail", "Forbidden")
    return JSONResponse(
        status_code=403,
        content={"error": {"code": "FORBIDDEN", "message": detail, "details": []}},
    )


@app.exception_handler(503)
async def service_unavailable_handler(request: Request, exc) -> JSONResponse:
    """Return 503 in consistent error format."""
    detail = getattr(exc, "detail", "Service unavailable")
    return JSONResponse(
        status_code=503,
        content={
            "error": {
                "code": "SERVICE_UNAVAILABLE",
                "message": detail,
                "details": [],
            }
        },
    )


@app.exception_handler(Exception)
async def unhandled_exception_handler(request: Request, exc: Exception) -> JSONResponse:
    """Catch-all handler for unhandled exceptions.

    Detects specific error types:
    - Database connection errors → CRITICAL log + 503 SERVICE_UNAVAILABLE
    - gRPC UNAVAILABLE errors → ERROR log + 503 SERVICE_UNAVAILABLE
    - All other exceptions → ERROR log with stack trace + 500 INTERNAL_ERROR
    """
    # Database connection errors: log at CRITICAL and return 503
    if _is_database_connection_error(exc):
        logger.critical(
            "Database connection error: %s", exc, exc_info=True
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

    # gRPC connection failures: log at ERROR and return 503
    if isinstance(exc, grpc.aio.AioRpcError) and exc.code() == grpc.StatusCode.UNAVAILABLE:
        logger.error(
            "gRPC service unavailable: %s", exc, exc_info=True
        )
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

    # All other unhandled exceptions: log at ERROR and return 500
    logger.error(
        "Unhandled exception: %s", exc, exc_info=True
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


def _is_database_connection_error(exc: Exception) -> bool:
    """Check if an exception represents a database connection failure."""
    if isinstance(exc, ConnectionRefusedError):
        return True

    if isinstance(exc, OSError):
        connection_messages = [
            "connect",
            "connection",
            "refused",
            "network",
            "unreachable",
        ]
        exc_msg = str(exc).lower()
        if any(msg in exc_msg for msg in connection_messages):
            return True

    # asyncpg connection exceptions
    try:
        import asyncpg

        if isinstance(
            exc,
            (
                asyncpg.exceptions.ConnectionDoesNotExistError,
                asyncpg.exceptions.CannotConnectNowError,
            ),
        ):
            return True
    except ImportError:
        pass

    return False


@app.get("/health")
async def health_check():
    """Health check endpoint."""
    return {"status": "healthy", "service": "borrow_service"}
