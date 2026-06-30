# Book Service - FastAPI application entry point

import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException

from book_service.config import get_settings
from book_service.logging_config import setup_logging

settings = get_settings()

# Configure structured JSON logging before app creation
setup_logging("book_service", settings.log_level)

logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Manage application lifecycle: startup and shutdown.

    Startup:
      - Start gRPC server for inter-service communication
    Shutdown:
      - Gracefully stop gRPC server
    """
    # Startup: start gRPC server
    from book_service.grpc_server.server import serve

    grpc_server = await serve()
    logger.info("gRPC server started on port %s", settings.grpc_port)
    yield
    # Shutdown: stop gRPC server gracefully
    await grpc_server.stop(grace=5)
    logger.info("gRPC server stopped")


app = FastAPI(
    title="Library Book Service",
    description="Manages the book catalog for the library management system.",
    version="1.0.0",
    lifespan=lifespan,
)

# --- Register Middleware ---
# NOTE: Starlette executes middleware in REVERSE registration order.
# Last registered = outermost (runs first on request, last on response)

from book_service.middleware.idempotency import IdempotencyMiddleware  # noqa: E402
from book_service.middleware import RequestCorrelationMiddleware, RequestLoggingMiddleware  # noqa: E402
from fastapi.middleware.cors import CORSMiddleware  # noqa: E402

# Register idempotency middleware (innermost)
app.add_middleware(
    IdempotencyMiddleware,
    redis_url=settings.valkey_url,
    ttl=settings.idempotency_ttl_seconds,
)

# Register request logging middleware
app.add_middleware(RequestLoggingMiddleware)

# Register correlation middleware
app.add_middleware(RequestCorrelationMiddleware)

# Register CORS middleware (outermost — must wrap everything including error responses)
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:3000"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
    expose_headers=["X-Request-ID"],
)

# Register correlation middleware (outermost - Requirements 3.1, 3.2, 3.5)
app.add_middleware(RequestCorrelationMiddleware)

# --- Register Routers ---

from book_service.api.routes.auth import router as auth_router  # noqa: E402
from book_service.api.routes.books import router as books_router  # noqa: E402

app.include_router(auth_router)
app.include_router(books_router)


# --- Exception Handlers for Consistent Error Response Format ---
# All errors follow: {"error": {"code": "...", "message": "...", "details": [...]}}


@app.exception_handler(StarletteHTTPException)
async def http_exception_handler(request: Request, exc: StarletteHTTPException):
    """Handle HTTP exceptions with consistent error response format."""
    # Map status codes to error codes
    status_code_map = {
        400: "BAD_REQUEST",
        401: "UNAUTHORIZED",
        403: "FORBIDDEN",
        404: "NOT_FOUND",
        409: "CONFLICT",
        422: "UNPROCESSABLE_ENTITY",
        429: "TOO_MANY_REQUESTS",
        503: "SERVICE_UNAVAILABLE",
    }
    code = status_code_map.get(exc.status_code, "INTERNAL_ERROR")
    message = exc.detail if isinstance(exc.detail, str) else str(exc.detail)

    return JSONResponse(
        status_code=exc.status_code,
        content={
            "error": {
                "code": code,
                "message": message,
                "details": [],
            }
        },
    )


@app.exception_handler(RequestValidationError)
async def validation_exception_handler(request: Request, exc: RequestValidationError):
    """Handle request validation errors with field-level details."""
    details = []
    for error in exc.errors():
        field = ".".join(str(loc) for loc in error["loc"] if loc != "body")
        details.append(
            {
                "field": field,
                "reason": error["msg"],
            }
        )

    return JSONResponse(
        status_code=422,
        content={
            "error": {
                "code": "UNPROCESSABLE_ENTITY",
                "message": "Validation failed",
                "details": details,
            }
        },
    )


@app.exception_handler(Exception)
async def unhandled_exception_handler(request: Request, exc: Exception):
    """Catch-all handler for unhandled exceptions.

    Differentiates between database connection errors (CRITICAL, 503) and
    generic unhandled exceptions (ERROR, 500). User-facing messages never
    contain internal exception details.
    """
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


# --- Health Check ---


@app.get("/health")
async def health_check():
    """Health check endpoint."""
    return {"status": "healthy", "service": "book_service"}
