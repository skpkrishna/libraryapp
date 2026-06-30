"""Request/response logging middleware for the Borrow Service."""

import logging
import time

from starlette.middleware.base import BaseHTTPMiddleware, RequestResponseEndpoint
from starlette.requests import Request
from starlette.responses import Response

logger = logging.getLogger(__name__)


class RequestLoggingMiddleware(BaseHTTPMiddleware):
    """
    Logs on request: method, path, query_params, client_ip (INFO level).
    Logs on response: status_code, duration_ms (INFO level).
    Does NOT log request or response bodies.
    """

    async def dispatch(
        self, request: Request, call_next: RequestResponseEndpoint
    ) -> Response:
        # Log request details
        client_ip = request.client.host if request.client else "unknown"
        query_params = str(request.query_params) if request.query_params else ""

        logger.info(
            "Request received",
            extra={
                "method": request.method,
                "path": request.url.path,
                "query_params": query_params,
                "client_ip": client_ip,
            },
        )

        # Measure response time
        start_time = time.perf_counter()
        response = await call_next(request)
        duration_ms = (time.perf_counter() - start_time) * 1000

        # Log response details
        logger.info(
            "Response sent",
            extra={
                "status_code": response.status_code,
                "duration_ms": round(duration_ms, 2),
            },
        )

        return response
