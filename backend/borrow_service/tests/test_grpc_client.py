"""Unit tests for Borrow Service gRPC client."""

import uuid
from unittest.mock import AsyncMock, MagicMock, patch

import grpc
import grpc.aio
import pytest

from borrow_service.grpc_client.client import BookServiceClient, BookServiceUnavailable


@pytest.fixture
def mock_settings():
    """Create mock settings for testing."""
    with patch("borrow_service.grpc_client.client.get_settings") as mock:
        settings = MagicMock()
        settings.grpc_book_service_host = "localhost"
        settings.grpc_book_service_port = 50051
        settings.grpc_timeout_seconds = 5.0
        mock.return_value = settings
        yield settings


@pytest.fixture
def client(mock_settings):
    """Create a BookServiceClient with mocked channel and stub."""
    with patch("borrow_service.grpc_client.client.grpc.aio.insecure_channel") as mock_channel:
        mock_ch = MagicMock()
        mock_channel.return_value = mock_ch
        with patch(
            "borrow_service.grpc_client.client.book_pb2_grpc.BookAvailabilityServiceStub"
        ) as mock_stub_cls:
            mock_stub = MagicMock()
            mock_stub_cls.return_value = mock_stub
            c = BookServiceClient()
            c._mock_stub = mock_stub
            yield c


@pytest.mark.asyncio
async def test_check_availability_success(client):
    """check_availability returns (quantity, found) on success."""
    mock_response = MagicMock()
    mock_response.available_quantity = 5
    mock_response.found = True
    client._mock_stub.CheckAvailability = AsyncMock(return_value=mock_response)
    client.stub = client._mock_stub

    book_id = str(uuid.uuid4())
    quantity, found = await client.check_availability(book_id)

    assert quantity == 5
    assert found is True
    client._mock_stub.CheckAvailability.assert_called_once()


@pytest.mark.asyncio
async def test_check_availability_book_not_found(client):
    """check_availability returns (0, False) when book does not exist."""
    mock_response = MagicMock()
    mock_response.available_quantity = 0
    mock_response.found = False
    client._mock_stub.CheckAvailability = AsyncMock(return_value=mock_response)
    client.stub = client._mock_stub

    book_id = str(uuid.uuid4())
    quantity, found = await client.check_availability(book_id)

    assert quantity == 0
    assert found is False


@pytest.mark.asyncio
async def test_check_availability_grpc_error(client):
    """check_availability raises BookServiceUnavailable on gRPC error."""
    error = grpc.aio.AioRpcError(
        code=grpc.StatusCode.UNAVAILABLE,
        initial_metadata=grpc.aio.Metadata(),
        trailing_metadata=grpc.aio.Metadata(),
        details="Connection refused",
    )
    client._mock_stub.CheckAvailability = AsyncMock(side_effect=error)
    client.stub = client._mock_stub

    with pytest.raises(BookServiceUnavailable, match="gRPC CheckAvailability failed"):
        await client.check_availability(str(uuid.uuid4()))


@pytest.mark.asyncio
async def test_decrement_quantity_success(client):
    """decrement_quantity returns (updated_qty, True, '') on success."""
    mock_response = MagicMock()
    mock_response.updated_quantity = 4
    mock_response.success = True
    mock_response.error_message = ""
    client._mock_stub.DecrementQuantity = AsyncMock(return_value=mock_response)
    client.stub = client._mock_stub

    book_id = str(uuid.uuid4())
    qty, success, err = await client.decrement_quantity(book_id)

    assert qty == 4
    assert success is True
    assert err == ""


@pytest.mark.asyncio
async def test_decrement_quantity_insufficient(client):
    """decrement_quantity returns failure when book has no availability."""
    mock_response = MagicMock()
    mock_response.updated_quantity = 0
    mock_response.success = False
    mock_response.error_message = "Insufficient availability"
    client._mock_stub.DecrementQuantity = AsyncMock(return_value=mock_response)
    client.stub = client._mock_stub

    book_id = str(uuid.uuid4())
    qty, success, err = await client.decrement_quantity(book_id)

    assert qty == 0
    assert success is False
    assert err == "Insufficient availability"


@pytest.mark.asyncio
async def test_decrement_quantity_grpc_error(client):
    """decrement_quantity raises BookServiceUnavailable on gRPC error."""
    error = grpc.aio.AioRpcError(
        code=grpc.StatusCode.DEADLINE_EXCEEDED,
        initial_metadata=grpc.aio.Metadata(),
        trailing_metadata=grpc.aio.Metadata(),
        details="Deadline exceeded",
    )
    client._mock_stub.DecrementQuantity = AsyncMock(side_effect=error)
    client.stub = client._mock_stub

    with pytest.raises(BookServiceUnavailable, match="gRPC DecrementQuantity failed"):
        await client.decrement_quantity(str(uuid.uuid4()))


@pytest.mark.asyncio
async def test_increment_quantity_success(client):
    """increment_quantity returns (updated_qty, True, '') on success."""
    mock_response = MagicMock()
    mock_response.updated_quantity = 6
    mock_response.success = True
    mock_response.error_message = ""
    client._mock_stub.IncrementQuantity = AsyncMock(return_value=mock_response)
    client.stub = client._mock_stub

    book_id = str(uuid.uuid4())
    qty, success, err = await client.increment_quantity(book_id)

    assert qty == 6
    assert success is True
    assert err == ""


@pytest.mark.asyncio
async def test_increment_quantity_grpc_error(client):
    """increment_quantity raises BookServiceUnavailable on gRPC error."""
    error = grpc.aio.AioRpcError(
        code=grpc.StatusCode.UNAVAILABLE,
        initial_metadata=grpc.aio.Metadata(),
        trailing_metadata=grpc.aio.Metadata(),
        details="Connection refused",
    )
    client._mock_stub.IncrementQuantity = AsyncMock(side_effect=error)
    client.stub = client._mock_stub

    with pytest.raises(BookServiceUnavailable, match="gRPC IncrementQuantity failed"):
        await client.increment_quantity(str(uuid.uuid4()))


@pytest.mark.asyncio
async def test_close(client):
    """close() closes the gRPC channel."""
    client.channel = AsyncMock()
    await client.close()
    client.channel.close.assert_called_once()


@pytest.mark.asyncio
async def test_timeout_configured(mock_settings):
    """Client uses the configured timeout from settings."""
    mock_settings.grpc_timeout_seconds = 3.0
    with patch("borrow_service.grpc_client.client.grpc.aio.insecure_channel"):
        with patch(
            "borrow_service.grpc_client.client.book_pb2_grpc.BookAvailabilityServiceStub"
        ):
            c = BookServiceClient()
            assert c.timeout == 3.0
