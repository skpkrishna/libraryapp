"""Book business logic service."""

import uuid
from datetime import datetime, timezone

from fastapi import HTTPException
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from book_service.models.book import Book
from book_service.schemas.book import BookCreate, BookUpdate
from book_service.services.cache_service import CacheService


class BookService:
    """Handles book CRUD operations with caching and validation."""

    def __init__(self, db: AsyncSession, cache: CacheService) -> None:
        self.db = db
        self.cache = cache

    async def create_book(self, data: BookCreate) -> Book:
        """Create a new book record.

        Sets available_quantity equal to total_quantity on creation.
        Raises 409 if ISBN already exists.
        """
        book = Book(
            title=data.title,
            author=data.author,
            isbn=data.isbn,
            total_quantity=data.total_quantity,
            available_quantity=data.total_quantity,
        )
        self.db.add(book)
        try:
            await self.db.commit()
            await self.db.refresh(book)
        except IntegrityError:
            await self.db.rollback()
            raise HTTPException(
                status_code=409,
                detail={
                    "error": {
                        "code": "CONFLICT",
                        "message": f"A book with ISBN '{data.isbn}' already exists",
                    }
                },
            )
        return book

    async def get_book(self, book_id: str) -> Book:
        """Retrieve a book by ID.

        Checks cache first; on miss, fetches from DB and populates cache.
        Raises 404 if the book does not exist.
        """
        # Try cache first
        cached = await self.cache.get_book(book_id)
        if cached is not None:
            return Book(**cached)

        # Fallback to database
        result = await self.db.execute(
            select(Book).where(Book.id == uuid.UUID(book_id))
        )
        book = result.scalar_one_or_none()
        if book is None:
            raise HTTPException(
                status_code=404,
                detail={
                    "error": {
                        "code": "NOT_FOUND",
                        "message": f"Book with id '{book_id}' was not found",
                    }
                },
            )

        # Populate cache on miss
        await self.cache.set_book(book_id, _book_to_dict(book))
        return book

    async def list_books(
        self, page: int = 1, page_size: int = 20
    ) -> tuple[list[Book], int]:
        """Return a paginated list of books with total count.

        Clamps page_size to a maximum of 100.
        """
        # Clamp page_size
        page_size = min(page_size, 100)
        page_size = max(page_size, 1)
        page = max(page, 1)

        offset = (page - 1) * page_size

        # Get total count
        count_result = await self.db.execute(select(func.count(Book.id)))
        total_count = count_result.scalar_one()

        # Get items
        result = await self.db.execute(
            select(Book)
            .order_by(Book.created_at.desc())
            .offset(offset)
            .limit(page_size)
        )
        items = list(result.scalars().all())

        return items, total_count

    async def update_book(self, book_id: str, data: BookUpdate) -> Book:
        """Apply a partial update to a book.

        Only non-None fields are updated. Validates ISBN uniqueness
        if ISBN is changed. Invalidates cache after update.
        Raises 404 if book not found.
        """
        # Get existing book
        result = await self.db.execute(
            select(Book).where(Book.id == uuid.UUID(book_id))
        )
        book = result.scalar_one_or_none()
        if book is None:
            raise HTTPException(
                status_code=404,
                detail={
                    "error": {
                        "code": "NOT_FOUND",
                        "message": f"Book with id '{book_id}' was not found",
                    }
                },
            )

        # Apply partial update (only non-None fields)
        update_data = data.model_dump(exclude_unset=True)
        if not update_data:
            return book

        for field, value in update_data.items():
            if value is not None:
                setattr(book, field, value)

        # If total_quantity changed, adjust available_quantity proportionally
        if "total_quantity" in update_data and update_data["total_quantity"] is not None:
            new_total = update_data["total_quantity"]
            # Ensure available_quantity doesn't exceed new total
            if book.available_quantity > new_total:
                book.available_quantity = new_total

        book.updated_at = datetime.now(timezone.utc)

        try:
            await self.db.commit()
            await self.db.refresh(book)
        except IntegrityError:
            await self.db.rollback()
            raise HTTPException(
                status_code=409,
                detail={
                    "error": {
                        "code": "CONFLICT",
                        "message": f"A book with ISBN '{data.isbn}' already exists",
                    }
                },
            )

        # Invalidate cache
        await self.cache.invalidate_book(book_id)
        return book

    async def delete_book(self, book_id: str) -> None:
        """Delete a book from the catalog.

        Checks that the book has no active borrows before deletion.
        Invalidates cache after deletion.
        Raises 404 if book not found, 409 if book has active borrows.
        """
        # Get existing book
        result = await self.db.execute(
            select(Book).where(Book.id == uuid.UUID(book_id))
        )
        book = result.scalar_one_or_none()
        if book is None:
            raise HTTPException(
                status_code=404,
                detail={
                    "error": {
                        "code": "NOT_FOUND",
                        "message": f"Book with id '{book_id}' was not found",
                    }
                },
            )

        # Check for active borrows (available_quantity < total_quantity means
        # some copies are borrowed). This is a local check; gRPC-based check
        # can be added later for cross-service verification.
        if book.available_quantity < book.total_quantity:
            raise HTTPException(
                status_code=409,
                detail={
                    "error": {
                        "code": "CONFLICT",
                        "message": "Cannot delete book while it has outstanding borrows",
                    }
                },
            )

        await self.db.delete(book)
        await self.db.commit()

        # Invalidate cache
        await self.cache.invalidate_book(book_id)


def _book_to_dict(book: Book) -> dict:
    """Convert a Book model to a dict suitable for cache serialization."""
    return {
        "id": str(book.id),
        "title": book.title,
        "author": book.author,
        "isbn": book.isbn,
        "total_quantity": book.total_quantity,
        "available_quantity": book.available_quantity,
        "created_at": book.created_at.isoformat(),
        "updated_at": book.updated_at.isoformat(),
    }
