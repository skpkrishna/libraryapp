"""gRPC client package for Book Service communication."""

from borrow_service.grpc_client.client import BookServiceClient, BookServiceUnavailable

__all__ = ["BookServiceClient", "BookServiceUnavailable"]
