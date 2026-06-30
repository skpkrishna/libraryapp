"""BorrowRecord SQLModel definition."""

import uuid
from datetime import datetime, timezone
from decimal import Decimal
from enum import Enum

import sqlalchemy as sa
from sqlmodel import Field, SQLModel


class BorrowStatus(str, Enum):
    """Status of a borrow record."""

    ACTIVE = "active"
    RETURNED = "returned"
    OVERDUE = "overdue"


class BorrowRecord(SQLModel, table=True):
    """Record of a book borrow transaction."""

    __tablename__ = "borrow_records"

    id: uuid.UUID = Field(default_factory=uuid.uuid4, primary_key=True)
    book_id: uuid.UUID = Field(nullable=False, index=True)
    member_id: uuid.UUID = Field(
        nullable=False, foreign_key="members.id", index=True
    )
    borrow_date: datetime = Field(nullable=False)
    due_date: datetime = Field(nullable=False)
    return_date: datetime | None = Field(default=None)
    fine_amount: Decimal = Field(default=Decimal("0.00"), ge=0)
    status: BorrowStatus = Field(
        default=BorrowStatus.ACTIVE,
        sa_column=sa.Column(sa.String(), nullable=False, default=BorrowStatus.ACTIVE.value),
    )
    created_at: datetime = Field(
        default_factory=datetime.utcnow
    )
    updated_at: datetime = Field(
        default_factory=datetime.utcnow
    )
