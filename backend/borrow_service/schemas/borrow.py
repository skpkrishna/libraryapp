"""Borrow request/response schemas."""

import uuid
from datetime import datetime
from decimal import Decimal

from pydantic import BaseModel, Field

from borrow_service.models.borrow_record import BorrowStatus


class BorrowRequest(BaseModel):
    """Request schema for borrowing a book."""

    book_id: uuid.UUID = Field(..., description="UUID of the book to borrow")
    member_id: uuid.UUID | None = Field(None, description="UUID of the member to borrow for (staff/admin only)")


class BorrowResponse(BaseModel):
    """Response schema for a single borrow record."""

    id: uuid.UUID
    book_id: uuid.UUID
    member_id: uuid.UUID
    borrow_date: datetime
    due_date: datetime
    return_date: datetime | None = None
    fine_amount: Decimal
    status: BorrowStatus
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}


class ReturnResponse(BaseModel):
    """Response schema for a book return operation."""

    id: uuid.UUID
    book_id: uuid.UUID
    member_id: uuid.UUID
    borrow_date: datetime
    due_date: datetime
    return_date: datetime | None = None
    fine_amount: Decimal
    status: BorrowStatus
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}


class PaginatedBorrowsResponse(BaseModel):
    """Response schema for a paginated list of borrow records."""

    items: list[BorrowResponse]
    total_count: int
    page: int
    page_size: int
