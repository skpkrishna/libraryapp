"""Unit tests for Book Service gRPC server implementation."""

import uuid
from contextlib import asynccontextmanager
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
import pytest_asyncio

from book_service.grpc_server import book_pb2
from book_service.grpc_server.book_service_impl import BookAvailabilityServiceImpl
from book_service.models.book import Book


def _make_book(available_quantity=5, total_quantity=10, book_id=None):
    """Create a Book instance for testing."""
    book = Book(
        id=book_id or uuid.uuid4(),
        title="Test Book",
        author="Author",
        isbn="1234567890123",
        total_quantity=total_quantity,
        available_quantity=available_quantity,
    )
    return book


def _make_session_factory(book=None):
    """Create a mock async session factory that returns the given book."""
    mock_session = AsyncMock()
    mock_result = MagicMock()
    mock_result.scalar_one_or_none.return_value = book
    mock_session.execute.return_value = mock_result
    mock_session.commit = AsyncMock()
    mock_session.refresh = AsyncMock()
    mock_session.add = MagicMock()

    @asynccontextmanager
    async def session_factory():
        yield mock_session

    return session_factory, mock_session


@pytest.mark.asyncio
async def test_check_availability_book_found():
    """CheckAvailability returns available_quantity and found=True when book exists."""
    book = _make_book(available_quantity=3)
    session_factory, _ = _make_session_factory(book)
    service = BookAvailabilityServiceImpl(session_factory)

    request = book_pb2.BookRequest(book_id=str(book.id))
    response = await service.CheckAvailability(request, None)

    assert response.book_id == str(book.id)
    assert response.available_quantity == 3
    assert response.found is True


@pytest.mark.asyncio
async def test_check_availability_book_not_found():
    """CheckAvailability returns found=False when book doesn't exist."""
    session_factory, _ = _make_session_factory(None)
    service = BookAvailabilityServiceImpl(session_factory)

    book_id = str(uuid.uuid4())
    request = book_pb2.BookRequest(book_id=book_id)
    response = await service.CheckAvailability(request, None)

    assert response.book_id == book_id
    assert response.available_quantity == 0
    assert response.found is False


@pytest.mark.asyncio
async def test_check_availability_invalid_uuid():
    """CheckAvailability returns found=False for an invalid UUID."""
    session_factory, _ = _make_session_factory(None)
    service = BookAvailabilityServiceImpl(session_factory)

    request = book_pb2.BookRequest(book_id="not-a-uuid")
    response = await service.CheckAvailability(request, None)

    assert response.found is False
    assert response.available_quantity == 0


@pytest.mark.asyncio
async def test_decrement_quantity_success():
    """DecrementQuantity decrements by 1 when availability > 0."""
    book = _make_book(available_quantity=5, total_quantity=10)
    session_factory, mock_session = _make_session_factory(book)
    service = BookAvailabilityServiceImpl(session_factory)

    request = book_pb2.BookRequest(book_id=str(book.id))
    response = await service.DecrementQuantity(request, None)

    assert response.success is True
    assert response.updated_quantity == 4
    assert response.error_message == ""
    mock_session.commit.assert_called_once()


@pytest.mark.asyncio
async def test_decrement_quantity_insufficient():
    """DecrementQuantity fails when available_quantity is 0."""
    book = _make_book(available_quantity=0, total_quantity=10)
    session_factory, mock_session = _make_session_factory(book)
    service = BookAvailabilityServiceImpl(session_factory)

    request = book_pb2.BookRequest(book_id=str(book.id))
    response = await service.DecrementQuantity(request, None)

    assert response.success is False
    assert response.error_message == "Insufficient availability"
    assert response.updated_quantity == 0
    mock_session.commit.assert_not_called()


@pytest.mark.asyncio
async def test_decrement_quantity_book_not_found():
    """DecrementQuantity fails when book doesn't exist."""
    session_factory, _ = _make_session_factory(None)
    service = BookAvailabilityServiceImpl(session_factory)

    request = book_pb2.BookRequest(book_id=str(uuid.uuid4()))
    response = await service.DecrementQuantity(request, None)

    assert response.success is False
    assert response.error_message == "Book not found"


@pytest.mark.asyncio
async def test_increment_quantity_success():
    """IncrementQuantity increments by 1 when below total_quantity."""
    book = _make_book(available_quantity=5, total_quantity=10)
    session_factory, mock_session = _make_session_factory(book)
    service = BookAvailabilityServiceImpl(session_factory)

    request = book_pb2.BookRequest(book_id=str(book.id))
    response = await service.IncrementQuantity(request, None)

    assert response.success is True
    assert response.updated_quantity == 6
    assert response.error_message == ""
    mock_session.commit.assert_called_once()


@pytest.mark.asyncio
async def test_increment_quantity_at_max():
    """IncrementQuantity does not exceed total_quantity."""
    book = _make_book(available_quantity=10, total_quantity=10)
    session_factory, mock_session = _make_session_factory(book)
    service = BookAvailabilityServiceImpl(session_factory)

    request = book_pb2.BookRequest(book_id=str(book.id))
    response = await service.IncrementQuantity(request, None)

    assert response.success is True
    assert response.updated_quantity == 10
    assert response.error_message == ""
    mock_session.commit.assert_not_called()


@pytest.mark.asyncio
async def test_increment_quantity_book_not_found():
    """IncrementQuantity fails when book doesn't exist."""
    session_factory, _ = _make_session_factory(None)
    service = BookAvailabilityServiceImpl(session_factory)

    request = book_pb2.BookRequest(book_id=str(uuid.uuid4()))
    response = await service.IncrementQuantity(request, None)

    assert response.success is False
    assert response.error_message == "Book not found"
