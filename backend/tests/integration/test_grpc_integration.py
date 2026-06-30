"""Integration tests for gRPC communication between Book Service and Borrow Service.

These tests spin up an in-process async gRPC server with a mock servicer and use
the real gRPC channel/stub to verify end-to-end gRPC communication, timeout
handling, and error propagation.

Validates: Requirements 8.1, 8.2, 8.3, 8.4, 8.5, 8.6
"""

import asyncio
import uuid

import grpc
import grpc.aio
import pytest
import pytest_asyncio

from book_service.grpc_server import book_pb2, book_pb2_grpc
from borrow_service.grpc_client.client import BookServiceClient, BookServiceUnavailable


# ---------------------------------------------------------------------------
# Mock gRPC servicer for the in-process server
# ---------------------------------------------------------------------------

class MockBookAvailabilityServicer(book_pb2_grpc.BookAvailabilityServiceServicer):
    """Mock servicer that simulates book availability operations in-memory."""

    def __init__(self):
        # In-memory book store: {book_id_str: {"available": int, "total": int}}
        self.books = {}
        # If set, RPCs will sleep this long before responding (for timeout tests)
        self.response_delay = 0.0

    def add_book(self, book_id: str, available: int, total: int):
        """Add a book to the in-memory store."""
        self.books[book_id] = {"available": available, "total": total}

    async def CheckAvailability(self, request, context):
        if self.response_delay > 0:
            await asyncio.sleep(self.response_delay)

        book = self.books.get(request.book_id)
        if book is None:
            return book_pb2.AvailabilityResponse(
                book_id=request.book_id,
                available_quantity=0,
                found=False,
            )
        return book_pb2.AvailabilityResponse(
            book_id=request.book_id,
            available_quantity=book["available"],
            found=True,
        )

    async def DecrementQuantity(self, request, context):
        if self.response_delay > 0:
            await asyncio.sleep(self.response_delay)

        book = self.books.get(request.book_id)
        if book is None:
            return book_pb2.QuantityUpdateResponse(
                book_id=request.book_id,
                updated_quantity=0,
                success=False,
                error_message="Book not found",
            )
        if book["available"] <= 0:
            return book_pb2.QuantityUpdateResponse(
                book_id=request.book_id,
                updated_quantity=book["available"],
                success=False,
                error_message="Insufficient availability",
            )
        book["available"] -= 1
        return book_pb2.QuantityUpdateResponse(
            book_id=request.book_id,
            updated_quantity=book["available"],
            success=True,
            error_message="",
        )

    async def IncrementQuantity(self, request, context):
        if self.response_delay > 0:
            await asyncio.sleep(self.response_delay)

        book = self.books.get(request.book_id)
        if book is None:
            return book_pb2.QuantityUpdateResponse(
                book_id=request.book_id,
                updated_quantity=0,
                success=False,
                error_message="Book not found",
            )
        if book["available"] >= book["total"]:
            return book_pb2.QuantityUpdateResponse(
                book_id=request.book_id,
                updated_quantity=book["available"],
                success=True,
                error_message="",
            )
        book["available"] += 1
        return book_pb2.QuantityUpdateResponse(
            book_id=request.book_id,
            updated_quantity=book["available"],
            success=True,
            error_message="",
        )


# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------

@pytest_asyncio.fixture
async def grpc_servicer():
    """Provide the mock servicer instance for test setup."""
    return MockBookAvailabilityServicer()


@pytest_asyncio.fixture
async def grpc_server_and_channel(grpc_servicer):
    """Start an in-process async gRPC server and provide a connected channel + stub.

    Yields (servicer, stub, channel) so tests can manipulate the servicer state
    and make calls through the stub.
    """
    server = grpc.aio.server()
    book_pb2_grpc.add_BookAvailabilityServiceServicer_to_server(grpc_servicer, server)
    # Use a random available port
    port = server.add_insecure_port("[::]:0")
    await server.start()

    channel = grpc.aio.insecure_channel(f"localhost:{port}")
    stub = book_pb2_grpc.BookAvailabilityServiceStub(channel)

    yield grpc_servicer, stub, channel

    await channel.close()
    await server.stop(grace=0)


# ---------------------------------------------------------------------------
# Test: CheckAvailability returns correct availability for an existing book
# Validates: Requirement 8.3
# ---------------------------------------------------------------------------

@pytest.mark.asyncio
async def test_check_availability_existing_book(grpc_server_and_channel):
    """CheckAvailability returns correct availability for an existing book."""
    servicer, stub, _ = grpc_server_and_channel
    book_id = str(uuid.uuid4())
    servicer.add_book(book_id, available=7, total=10)

    request = book_pb2.BookRequest(book_id=book_id)
    response = await stub.CheckAvailability(request, timeout=5.0)

    assert response.book_id == book_id
    assert response.available_quantity == 7
    assert response.found is True


# ---------------------------------------------------------------------------
# Test: CheckAvailability returns found=False for non-existent book
# Validates: Requirement 8.8
# ---------------------------------------------------------------------------

@pytest.mark.asyncio
async def test_check_availability_nonexistent_book(grpc_server_and_channel):
    """CheckAvailability returns found=False for a non-existent book."""
    servicer, stub, _ = grpc_server_and_channel
    book_id = str(uuid.uuid4())  # Not added to servicer

    request = book_pb2.BookRequest(book_id=book_id)
    response = await stub.CheckAvailability(request, timeout=5.0)

    assert response.book_id == book_id
    assert response.available_quantity == 0
    assert response.found is False


# ---------------------------------------------------------------------------
# Test: DecrementQuantity decrements correctly when available > 0
# Validates: Requirement 8.4
# ---------------------------------------------------------------------------

@pytest.mark.asyncio
async def test_decrement_quantity_success(grpc_server_and_channel):
    """DecrementQuantity decrements correctly when available > 0."""
    servicer, stub, _ = grpc_server_and_channel
    book_id = str(uuid.uuid4())
    servicer.add_book(book_id, available=5, total=10)

    request = book_pb2.BookRequest(book_id=book_id)
    response = await stub.DecrementQuantity(request, timeout=5.0)

    assert response.success is True
    assert response.updated_quantity == 4
    assert response.error_message == ""
    # Verify internal state was updated
    assert servicer.books[book_id]["available"] == 4


# ---------------------------------------------------------------------------
# Test: DecrementQuantity fails with error when available = 0
# Validates: Requirement 8.7
# ---------------------------------------------------------------------------

@pytest.mark.asyncio
async def test_decrement_quantity_zero_available(grpc_server_and_channel):
    """DecrementQuantity fails with error when available = 0."""
    servicer, stub, _ = grpc_server_and_channel
    book_id = str(uuid.uuid4())
    servicer.add_book(book_id, available=0, total=10)

    request = book_pb2.BookRequest(book_id=book_id)
    response = await stub.DecrementQuantity(request, timeout=5.0)

    assert response.success is False
    assert response.error_message == "Insufficient availability"
    assert response.updated_quantity == 0
    # Verify state unchanged
    assert servicer.books[book_id]["available"] == 0


# ---------------------------------------------------------------------------
# Test: IncrementQuantity increments correctly when below total
# Validates: Requirement 8.5
# ---------------------------------------------------------------------------

@pytest.mark.asyncio
async def test_increment_quantity_success(grpc_server_and_channel):
    """IncrementQuantity increments correctly when below total."""
    servicer, stub, _ = grpc_server_and_channel
    book_id = str(uuid.uuid4())
    servicer.add_book(book_id, available=3, total=10)

    request = book_pb2.BookRequest(book_id=book_id)
    response = await stub.IncrementQuantity(request, timeout=5.0)

    assert response.success is True
    assert response.updated_quantity == 4
    assert response.error_message == ""
    # Verify internal state was updated
    assert servicer.books[book_id]["available"] == 4


# ---------------------------------------------------------------------------
# Test: IncrementQuantity stays at total when already at max
# Validates: Requirement 8.5
# ---------------------------------------------------------------------------

@pytest.mark.asyncio
async def test_increment_quantity_at_max(grpc_server_and_channel):
    """IncrementQuantity stays at total when already at max."""
    servicer, stub, _ = grpc_server_and_channel
    book_id = str(uuid.uuid4())
    servicer.add_book(book_id, available=10, total=10)

    request = book_pb2.BookRequest(book_id=book_id)
    response = await stub.IncrementQuantity(request, timeout=5.0)

    assert response.success is True
    assert response.updated_quantity == 10
    assert response.error_message == ""
    # Verify state unchanged
    assert servicer.books[book_id]["available"] == 10


# ---------------------------------------------------------------------------
# Test: Timeout handling - simulate a slow response and verify timeout error
# Validates: Requirement 8.6
# ---------------------------------------------------------------------------

@pytest.mark.asyncio
async def test_timeout_handling(grpc_server_and_channel):
    """Simulate a slow response and verify timeout error is raised."""
    servicer, stub, _ = grpc_server_and_channel
    book_id = str(uuid.uuid4())
    servicer.add_book(book_id, available=5, total=10)

    # Set a delay longer than the timeout we'll use
    servicer.response_delay = 3.0

    request = book_pb2.BookRequest(book_id=book_id)
    with pytest.raises(grpc.aio.AioRpcError) as exc_info:
        await stub.CheckAvailability(request, timeout=0.5)

    assert exc_info.value.code() == grpc.StatusCode.DEADLINE_EXCEEDED


# ---------------------------------------------------------------------------
# Test: Connection failure - verify BookServiceUnavailable is raised
# Validates: Requirement 8.6
# ---------------------------------------------------------------------------

@pytest.mark.asyncio
async def test_connection_failure_raises_book_service_unavailable():
    """Verify BookServiceUnavailable is raised when connecting to non-existent server."""
    # Create a client that points to a port where nothing is listening
    from unittest.mock import patch

    with patch("borrow_service.grpc_client.client.get_settings") as mock_settings:
        mock_settings.return_value.grpc_book_service_host = "localhost"
        mock_settings.return_value.grpc_book_service_port = 19999  # Nothing listening here
        mock_settings.return_value.grpc_timeout_seconds = 1.0

        client = BookServiceClient()
        try:
            with pytest.raises(BookServiceUnavailable):
                await client.check_availability(str(uuid.uuid4()))
        finally:
            await client.close()


# ---------------------------------------------------------------------------
# Test: Timeout propagation through BookServiceClient
# Validates: Requirement 8.6
# ---------------------------------------------------------------------------

@pytest.mark.asyncio
async def test_timeout_propagation_through_client():
    """Verify BookServiceClient raises BookServiceUnavailable on timeout."""
    # Start a server with a slow servicer
    servicer = MockBookAvailabilityServicer()
    book_id = str(uuid.uuid4())
    servicer.add_book(book_id, available=5, total=10)
    servicer.response_delay = 3.0

    server = grpc.aio.server()
    book_pb2_grpc.add_BookAvailabilityServiceServicer_to_server(servicer, server)
    port = server.add_insecure_port("[::]:0")
    await server.start()

    try:
        from unittest.mock import patch

        with patch("borrow_service.grpc_client.client.get_settings") as mock_settings:
            mock_settings.return_value.grpc_book_service_host = "localhost"
            mock_settings.return_value.grpc_book_service_port = port
            mock_settings.return_value.grpc_timeout_seconds = 0.5

            client = BookServiceClient()
            try:
                with pytest.raises(BookServiceUnavailable):
                    await client.check_availability(book_id)
            finally:
                await client.close()
    finally:
        await server.stop(grace=0)
