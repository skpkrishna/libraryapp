"""Request correlation middleware for tracking request IDs across the borrow service."""

import uuid

from starlette.middleware.base import BaseHTTPMiddleware, RequestResponseEndpoint
from starlette.requests import Request
from starlette.responses import Response

from borrow_service.correlation import request_id_ctx

HEADER_NAME = "X-Request-ID"


class RequestCorrelationMiddleware(BaseHTTPMiddleware):
    """
    Extracts X-Request-ID from incoming headers or generates UUID v4.
    Stores in contextvars for logger access.
    Adds X-Request-ID to response headers.
    """

    async def dispatch(
        self, request: Request, call_next: RequestResponseEndpoint
    ) -> Response:
        # Extract request ID from header or generate a new one
        request_id = request.headers.get(HEADER_NAME)
        if not request_id:
            request_id = str(uuid.uuid4())

        # Store in context variable for structured logging
        token = request_id_ctx.set(request_id)
        try:
            response = await call_next(request)
            # Add request ID to response headers
            response.headers[HEADER_NAME] = request_id
            return response
        finally:
            # Reset context variable
            request_id_ctx.reset(token)
