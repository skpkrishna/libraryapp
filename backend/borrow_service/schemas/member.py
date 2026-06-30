"""Member request/response schemas."""

import uuid
from datetime import datetime
from decimal import Decimal

from pydantic import BaseModel, EmailStr, Field


class MemberCreate(BaseModel):
    """Request schema for creating a new member."""

    name: str = Field(..., min_length=1, max_length=100)
    email: EmailStr = Field(...)


class MemberResponse(BaseModel):
    """Response schema for a single member."""

    id: uuid.UUID
    name: str
    email: str
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}


class MemberDetailResponse(BaseModel):
    """Response schema for member details including borrows and fines."""

    id: uuid.UUID
    name: str
    email: str
    active_borrows_count: int
    total_outstanding_fines: Decimal
    created_at: datetime
    updated_at: datetime


class PaginatedMembersResponse(BaseModel):
    """Response schema for a paginated list of members."""

    items: list[MemberResponse]
    total_count: int
    page: int
    page_size: int
