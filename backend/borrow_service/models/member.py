"""Member SQLModel definition."""

import uuid
from datetime import datetime, timezone

from sqlmodel import Field, SQLModel


class Member(SQLModel, table=True):
    """Library member who can borrow books."""

    __tablename__ = "members"

    id: uuid.UUID = Field(default_factory=uuid.uuid4, primary_key=True)
    name: str = Field(max_length=100, nullable=False)
    email: str = Field(max_length=254, nullable=False, unique=True, index=True)
    created_at: datetime = Field(
        default_factory=datetime.utcnow
    )
    updated_at: datetime = Field(
        default_factory=datetime.utcnow
    )
