"""Request logging middleware for the Book Service.

Logs HTTP request and response details at INFO level without
capturing request or response bodies.

Requirements: 4.1, 4.2, 4.5
"""

import logging
import time

from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request
from starlette.responses import Response

logger = logging.getLogger(__name__)


class RequestLoggingMiddleware(BaseHTTPMiddleware):
    """Middleware that logs request and response metadata.

    On request: logs method, path, query_params, and client_ip at INFO level.
    On response: logs status_code and duration_ms at INFO level.
    Does NOT log request or response bodies to avoid leaking sensitive data.
    """

    async def dispatch(self, request: Request, call_next) -> Response:
        """Process the request and log metadata."""
        method = request.method
        path = request.url.path
        query_params = str(request.query_params)
        client_ip = request.client.host if request.client else "unknown"

        logger.info(
            "Request started",
            extra={
                "method": method,
                "path": path,
                "query_params": query_params,
                "client_ip": client_ip,
            },
        )

        start_time = time.perf_counter()
        response = await call_next(request)
        duration_ms = (time.perf_counter() - start_time) * 1000

        logger.info(
            "Request completed",
            extra={
                "status_code": response.status_code,
                "duration_ms": round(duration_ms, 2),
            },
        )

        return response
