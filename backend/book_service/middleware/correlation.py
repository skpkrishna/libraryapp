"""Request correlation middleware for the Book Service.

Extracts or generates a unique request ID for every HTTP request, stores it
in a context variable for use by the structured logger, and includes it in
the response headers.

Requirements: 3.1, 3.2, 3.5
"""

import uuid

from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request
from starlette.responses import Response

from book_service.correlation import request_id_ctx


class RequestCorrelationMiddleware(BaseHTTPMiddleware):
    """Middleware that assigns a correlation ID to each request.

    Behavior:
    - If the incoming request contains an X-Request-ID header, its value is used.
    - Otherwise, a new UUID v4 is generated.
    - The ID is stored in the `request_id_ctx` context variable so loggers and
      downstream middleware can access it.
    - The ID is added to the response as the X-Request-ID header.
    """

    async def dispatch(self, request: Request, call_next) -> Response:
        """Process the request through the correlation pipeline."""
        # Extract existing request ID or generate a new one
        request_id = request.headers.get("X-Request-ID") or ""
        if not request_id:
            request_id = str(uuid.uuid4())

        # Store in context variable for logger access
        token = request_id_ctx.set(request_id)
        try:
            response = await call_next(request)
            # Add the request ID to response headers
            response.headers["X-Request-ID"] = request_id
            return response
        finally:
            # Reset the context variable after the request
            request_id_ctx.reset(token)
