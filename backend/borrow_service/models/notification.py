"""Notification SQLModel definition."""

import uuid
from datetime import date, datetime, timezone

from sqlalchemy import UniqueConstraint
from sqlmodel import Field, SQLModel


class Notification(SQLModel, table=True):
    """Due date reminder notification for a member."""

    __tablename__ = "notifications"
    __table_args__ = (
        UniqueConstraint("borrow_record_id", "notification_date"),
    )

    id: uuid.UUID = Field(default_factory=uuid.uuid4, primary_key=True)
    member_id: uuid.UUID = Field(
        nullable=False, foreign_key="members.id", index=True
    )
    borrow_record_id: uuid.UUID = Field(
        nullable=False, foreign_key="borrow_records.id"
    )
    book_title: str = Field(nullable=False)
    due_date: datetime = Field(nullable=False)
    notification_date: date = Field(nullable=False)
    is_read: bool = Field(default=False)
    created_at: datetime = Field(
        default_factory=datetime.utcnow
    )
