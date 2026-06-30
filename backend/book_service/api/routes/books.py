"""Book Service - Books API routes."""

from fastapi import APIRouter, Depends, Query, Response
from sqlalchemy.ext.asyncio import AsyncSession

from book_service.api.dependencies import get_cache_service
from book_service.auth.middleware import get_current_user, require_role
from book_service.db.session import get_db_session
from book_service.schemas.book import (
    BookCreate,
    BookResponse,
    BookUpdate,
    PaginatedBooksResponse,
)
from book_service.services.book_service import BookService
from book_service.services.cache_service import CacheService

router = APIRouter(prefix="/api/v1/books", tags=["books"])


@router.get("/", response_model=PaginatedBooksResponse)
async def list_books(
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    current_user: dict = Depends(get_current_user),
    db: AsyncSession = Depends(get_db_session),
    cache: CacheService = Depends(get_cache_service),
) -> PaginatedBooksResponse:
    """List books with pagination. Accessible to any authenticated user."""
    service = BookService(db, cache)
    items, total = await service.list_books(page, page_size)
    return PaginatedBooksResponse(
        items=items, total_count=total, page=page, page_size=page_size
    )


@router.get("/{book_id}", response_model=BookResponse)
async def get_book(
    book_id: str,
    current_user: dict = Depends(get_current_user),
    db: AsyncSession = Depends(get_db_session),
    cache: CacheService = Depends(get_cache_service),
) -> BookResponse:
    """Retrieve a single book by ID. Accessible to any authenticated user."""
    service = BookService(db, cache)
    return await service.get_book(book_id)


@router.post("/", response_model=BookResponse, status_code=201)
async def create_book(
    data: BookCreate,
    current_user: dict = Depends(require_role("staff", "admin")),
    db: AsyncSession = Depends(get_db_session),
    cache: CacheService = Depends(get_cache_service),
) -> BookResponse:
    """Create a new book. Requires staff or admin role."""
    service = BookService(db, cache)
    return await service.create_book(data)


@router.patch("/{book_id}", response_model=BookResponse)
async def update_book(
    book_id: str,
    data: BookUpdate,
    current_user: dict = Depends(require_role("staff", "admin")),
    db: AsyncSession = Depends(get_db_session),
    cache: CacheService = Depends(get_cache_service),
) -> BookResponse:
    """Partially update a book. Requires staff or admin role."""
    service = BookService(db, cache)
    return await service.update_book(book_id, data)


@router.delete("/{book_id}", status_code=204)
async def delete_book(
    book_id: str,
    current_user: dict = Depends(require_role("staff", "admin")),
    db: AsyncSession = Depends(get_db_session),
    cache: CacheService = Depends(get_cache_service),
) -> None:
    """Delete a book. Requires staff or admin role."""
    service = BookService(db, cache)
    await service.delete_book(book_id)
