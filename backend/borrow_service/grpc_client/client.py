"""gRPC client for Book Service communication."""

import grpc
import grpc.aio

from borrow_service.grpc_client import book_pb2
from borrow_service.grpc_client import book_pb2_grpc
from borrow_service.config import get_settings


class BookServiceUnavailable(Exception):
    """Raised when the Book Service gRPC channel is unavailable or a call fails."""

    pass


class BookServiceClient:
    """Async gRPC client for communicating with the Book Service.

    Provides methods for checking book availability and updating quantities
    via the BookAvailabilityService gRPC interface.

    Configured with a timeout of 5 seconds (from settings) and handles
    connection failures and timeouts by raising BookServiceUnavailable.
    """

    def __init__(self):
        settings = get_settings()
        self.channel = grpc.aio.insecure_channel(
            f"{settings.grpc_book_service_host}:{settings.grpc_book_service_port}"
        )
        self.stub = book_pb2_grpc.BookAvailabilityServiceStub(self.channel)
        self.timeout = settings.grpc_timeout_seconds

    async def check_availability(self, book_id: str) -> tuple[int, bool]:
        """Check book availability via gRPC.

        Args:
            book_id: UUID string of the book to check.

        Returns:
            A tuple of (available_quantity, found) where found indicates
            whether the book exists in the Book Service.

        Raises:
            BookServiceUnavailable: If the gRPC call fails due to timeout
                or connection issues.
        """
        try:
            request = book_pb2.BookRequest(book_id=book_id)
            response = await self.stub.CheckAvailability(
                request, timeout=self.timeout
            )
            return response.available_quantity, response.found
        except grpc.aio.AioRpcError as e:
            raise BookServiceUnavailable(
                f"gRPC CheckAvailability failed: {e.code()} - {e.details()}"
            )

    async def decrement_quantity(self, book_id: str) -> tuple[int, bool, str]:
        """Decrement book available quantity by 1 via gRPC.

        Args:
            book_id: UUID string of the book to decrement.

        Returns:
            A tuple of (updated_quantity, success, error_message) where success
            indicates whether the decrement was applied.

        Raises:
            BookServiceUnavailable: If the gRPC call fails due to timeout
                or connection issues.
        """
        try:
            request = book_pb2.BookRequest(book_id=book_id)
            response = await self.stub.DecrementQuantity(
                request, timeout=self.timeout
            )
            return response.updated_quantity, response.success, response.error_message
        except grpc.aio.AioRpcError as e:
            raise BookServiceUnavailable(
                f"gRPC DecrementQuantity failed: {e.code()} - {e.details()}"
            )

    async def increment_quantity(self, book_id: str) -> tuple[int, bool, str]:
        """Increment book available quantity by 1 via gRPC.

        Args:
            book_id: UUID string of the book to increment.

        Returns:
            A tuple of (updated_quantity, success, error_message) where success
            indicates whether the increment was applied.

        Raises:
            BookServiceUnavailable: If the gRPC call fails due to timeout
                or connection issues.
        """
        try:
            request = book_pb2.BookRequest(book_id=book_id)
            response = await self.stub.IncrementQuantity(
                request, timeout=self.timeout
            )
            return response.updated_quantity, response.success, response.error_message
        except grpc.aio.AioRpcError as e:
            raise BookServiceUnavailable(
                f"gRPC IncrementQuantity failed: {e.code()} - {e.details()}"
            )

    async def close(self):
        """Close the gRPC channel."""
        await self.channel.close()
