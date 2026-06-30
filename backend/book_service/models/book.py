"""Book SQLModel definition."""

import uuid
from datetime import datetime, timezone
from uuid import uuid4

from sqlmodel import Field, SQLModel


class Book(SQLModel, table=True):
    """Book table model for the library catalog."""

    __tablename__ = "books"

    id: uuid.UUID = Field(default_factory=uuid4, primary_key=True)
    title: str = Field(max_length=500, nullable=False)
    author: str = Field(max_length=200, nullable=False)
    isbn: str = Field(max_length=13, nullable=False, unique=True, index=True)
    total_quantity: int = Field(ge=1, le=10000, nullable=False)
    available_quantity: int = Field(ge=0, nullable=False)
    created_at: datetime = Field(
        default_factory=datetime.utcnow
    )
    updated_at: datetime = Field(
        default_factory=datetime.utcnow
    )
