"""Borrow Service - Borrows API routes.

Provides endpoints for borrowing and returning books, and querying borrow records.
"""

from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession

from borrow_service.api.dependencies import get_grpc_client, get_lock_service
from borrow_service.auth.middleware import get_current_user, require_role
from borrow_service.db.session import get_db_session
from borrow_service.grpc_client.client import BookServiceClient
from borrow_service.schemas.borrow import (
    BorrowRequest,
    BorrowResponse,
    PaginatedBorrowsResponse,
    ReturnResponse,
)
from borrow_service.services.borrow_service import BorrowService
from borrow_service.services.lock_service import DistributedLockService

router = APIRouter(prefix="/api/v1/borrows", tags=["borrows"])


@router.post("/", response_model=BorrowResponse, status_code=201)
async def borrow_book(
    data: BorrowRequest,
    current_user: dict = Depends(require_role("member", "staff", "admin")),
    db: AsyncSession = Depends(get_db_session),
    lock_service: DistributedLockService = Depends(get_lock_service),
    grpc_client: BookServiceClient = Depends(get_grpc_client),
):
    """Borrow a book.

    Members borrow using their own user_id. Staff/admin can also borrow on behalf
    of themselves (member_id defaults to current user).
    """
    service = BorrowService(db, lock_service, grpc_client)
    # Staff/admin can borrow on behalf of a member
    member_id = current_user["user_id"]
    if data.member_id and current_user["role"] in ("staff", "admin"):
        member_id = str(data.member_id)
    return await service.borrow_book(
        member_id=member_id, book_id=str(data.book_id)
    )


@router.post("/{borrow_id}/return", response_model=ReturnResponse)
async def return_book(
    borrow_id: str,
    current_user: dict = Depends(require_role("member", "staff", "admin")),
    db: AsyncSession = Depends(get_db_session),
    lock_service: DistributedLockService = Depends(get_lock_service),
    grpc_client: BookServiceClient = Depends(get_grpc_client),
):
    """Return a borrowed book by borrow record ID."""
    service = BorrowService(db, lock_service, grpc_client)
    return await service.return_book(borrow_id, member_id=current_user["user_id"])


@router.get("/", response_model=PaginatedBorrowsResponse)
async def list_borrows(
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    current_user: dict = Depends(get_current_user),
    db: AsyncSession = Depends(get_db_session),
    lock_service: DistributedLockService = Depends(get_lock_service),
    grpc_client: BookServiceClient = Depends(get_grpc_client),
):
    """List borrow records with pagination.

    Members can only see their own borrows. Staff/admin can see all records.
    """
    service = BorrowService(db, lock_service, grpc_client)
    # Members can only see their own borrows
    member_id = current_user["user_id"] if current_user["role"] == "member" else None
    items, total = await service.list_borrows(
        member_id=member_id, page=page, page_size=page_size
    )
    return PaginatedBorrowsResponse(
        items=items, total_count=total, page=page, page_size=page_size
    )


@router.get("/user/{user_id}", response_model=PaginatedBorrowsResponse)
async def get_user_borrows(
    user_id: str,
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    current_user: dict = Depends(get_current_user),
    db: AsyncSession = Depends(get_db_session),
    lock_service: DistributedLockService = Depends(get_lock_service),
    grpc_client: BookServiceClient = Depends(get_grpc_client),
):
    """Get borrow records for a specific user with pagination."""
    service = BorrowService(db, lock_service, grpc_client)
    items, total = await service.list_borrows(
        member_id=user_id, page=page, page_size=page_size
    )
    return PaginatedBorrowsResponse(
        items=items, total_count=total, page=page, page_size=page_size
    )


@router.get("/{borrow_id}", response_model=BorrowResponse)
async def get_borrow(
    borrow_id: str,
    current_user: dict = Depends(get_current_user),
    db: AsyncSession = Depends(get_db_session),
    lock_service: DistributedLockService = Depends(get_lock_service),
    grpc_client: BookServiceClient = Depends(get_grpc_client),
):
    """Get a single borrow record by ID."""
    service = BorrowService(db, lock_service, grpc_client)
    return await service.get_borrow(borrow_id)
