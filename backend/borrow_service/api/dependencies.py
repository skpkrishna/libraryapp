"""Borrow Service API dependencies for FastAPI dependency injection."""

from fastapi import Request
from redis.asyncio import Redis

from borrow_service.config import get_settings
from borrow_service.grpc_client.client import BookServiceClient
from borrow_service.services.lock_service import DistributedLockService


def get_lock_service() -> DistributedLockService:
    """Create a DistributedLockService backed by a Valkey client from settings."""
    settings = get_settings()
    redis = Redis.from_url(settings.valkey_url, decode_responses=True)
    return DistributedLockService(redis)


def get_grpc_client(request: Request) -> BookServiceClient:
    """Return the application-level BookServiceClient from lifespan state.

    Falls back to creating a new instance if app state is not available
    (e.g., during testing).
    """
    if hasattr(request.app.state, "grpc_client"):
        return request.app.state.grpc_client
    return BookServiceClient()
