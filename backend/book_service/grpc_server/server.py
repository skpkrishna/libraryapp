"""gRPC server startup for Book Service."""

import grpc

from book_service.config import get_settings
from book_service.db.session import async_session_factory
from book_service.grpc_server import book_pb2_grpc
from book_service.grpc_server.book_service_impl import BookAvailabilityServiceImpl


async def serve() -> grpc.aio.Server:
    """Create, configure, and start the async gRPC server.

    Returns the running server instance so callers can manage its lifecycle.
    """
    settings = get_settings()
    server = grpc.aio.server()
    service = BookAvailabilityServiceImpl(async_session_factory)
    book_pb2_grpc.add_BookAvailabilityServiceServicer_to_server(service, server)
    server.add_insecure_port(f"[::]:{settings.grpc_port}")
    await server.start()
    return server
