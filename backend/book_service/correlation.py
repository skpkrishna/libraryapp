"""Request correlation context variable for tracking request IDs across log entries."""

import contextvars

request_id_ctx: contextvars.ContextVar[str] = contextvars.ContextVar(
    "request_id", default=""
)
