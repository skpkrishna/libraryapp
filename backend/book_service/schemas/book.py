"""Book request/response schemas for CRUD operations."""

import uuid
from datetime import datetime

from pydantic import BaseModel, Field, field_validator


class BookCreate(BaseModel):
    """Request schema for creating a new book."""

    title: str = Field(..., min_length=1, max_length=500)
    author: str = Field(..., min_length=1, max_length=200)
    isbn: str = Field(..., min_length=13, max_length=13)
    total_quantity: int = Field(..., ge=1, le=10000)

    @field_validator("isbn")
    @classmethod
    def validate_isbn(cls, v: str) -> str:
        """ISBN must be exactly 13 digits."""
        if not v.isdigit():
            raise ValueError("ISBN must contain only digits")
        if len(v) != 13:
            raise ValueError("ISBN must be exactly 13 digits")
        return v


class BookUpdate(BaseModel):
    """Request schema for partially updating a book. All fields optional."""

    title: str | None = Field(default=None, min_length=1, max_length=500)
    author: str | None = Field(default=None, min_length=1, max_length=200)
    isbn: str | None = Field(default=None, min_length=13, max_length=13)
    total_quantity: int | None = Field(default=None, ge=1, le=10000)

    @field_validator("isbn")
    @classmethod
    def validate_isbn(cls, v: str | None) -> str | None:
        """ISBN must be exactly 13 digits if provided."""
        if v is None:
            return v
        if not v.isdigit():
            raise ValueError("ISBN must contain only digits")
        if len(v) != 13:
            raise ValueError("ISBN must be exactly 13 digits")
        return v


class BookResponse(BaseModel):
    """Response schema for a single book."""

    id: uuid.UUID
    title: str
    author: str
    isbn: str
    total_quantity: int
    available_quantity: int
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}


class PaginatedBooksResponse(BaseModel):
    """Response schema for a paginated list of books."""

    items: list[BookResponse]
    total_count: int
    page: int
    page_size: int
