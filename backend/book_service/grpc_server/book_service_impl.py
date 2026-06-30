"""BookAvailabilityService gRPC implementation."""

import uuid

from sqlmodel import select

from book_service.grpc_server import book_pb2, book_pb2_grpc
from book_service.models.book import Book


class BookAvailabilityServiceImpl(book_pb2_grpc.BookAvailabilityServiceServicer):
    """gRPC service that handles book availability checks and quantity updates."""

    def __init__(self, session_factory):
        self.session_factory = session_factory

    async def CheckAvailability(self, request, context):
        """Return the available quantity and found status for a book."""
        async with self.session_factory() as session:
            book = await self._get_book(session, request.book_id)
            if book is None:
                return book_pb2.AvailabilityResponse(
                    book_id=request.book_id,
                    available_quantity=0,
                    found=False,
                )
            return book_pb2.AvailabilityResponse(
                book_id=request.book_id,
                available_quantity=book.available_quantity,
                found=True,
            )

    async def DecrementQuantity(self, request, context):
        """Decrement available_quantity by 1 if > 0, return updated quantity."""
        async with self.session_factory() as session:
            book = await self._get_book(session, request.book_id)
            if book is None:
                return book_pb2.QuantityUpdateResponse(
                    book_id=request.book_id,
                    updated_quantity=0,
                    success=False,
                    error_message="Book not found",
                )
            if book.available_quantity <= 0:
                return book_pb2.QuantityUpdateResponse(
                    book_id=request.book_id,
                    updated_quantity=book.available_quantity,
                    success=False,
                    error_message="Insufficient availability",
                )
            book.available_quantity -= 1
            session.add(book)
            await session.commit()
            await session.refresh(book)
            return book_pb2.QuantityUpdateResponse(
                book_id=request.book_id,
                updated_quantity=book.available_quantity,
                success=True,
                error_message="",
            )

    async def IncrementQuantity(self, request, context):
        """Increment available_quantity by 1 (up to total_quantity), return updated quantity."""
        async with self.session_factory() as session:
            book = await self._get_book(session, request.book_id)
            if book is None:
                return book_pb2.QuantityUpdateResponse(
                    book_id=request.book_id,
                    updated_quantity=0,
                    success=False,
                    error_message="Book not found",
                )
            if book.available_quantity >= book.total_quantity:
                return book_pb2.QuantityUpdateResponse(
                    book_id=request.book_id,
                    updated_quantity=book.available_quantity,
                    success=True,
                    error_message="",
                )
            book.available_quantity += 1
            session.add(book)
            await session.commit()
            await session.refresh(book)
            return book_pb2.QuantityUpdateResponse(
                book_id=request.book_id,
                updated_quantity=book.available_quantity,
                success=True,
                error_message="",
            )

    async def _get_book(self, session, book_id_str: str):
        """Look up a book by UUID string. Returns None if invalid or not found."""
        try:
            book_uuid = uuid.UUID(book_id_str)
        except ValueError:
            return None
        result = await session.execute(select(Book).where(Book.id == book_uuid))
        return result.scalar_one_or_none()
