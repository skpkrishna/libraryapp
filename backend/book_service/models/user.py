"""User SQLModel definition."""

import uuid
from datetime import datetime, timezone
from enum import Enum
from uuid import uuid4

from sqlmodel import Field, SQLModel


class UserRole(str, Enum):
    """User role enumeration."""

    ADMIN = "admin"
    STAFF = "staff"
    MEMBER = "member"


class User(SQLModel, table=True):
    """User table model for authentication and authorization."""

    __tablename__ = "users"

    id: uuid.UUID = Field(default_factory=uuid4, primary_key=True)
    email: str = Field(max_length=254, nullable=False, unique=True, index=True)
    password_hash: str = Field(nullable=False)
    name: str = Field(max_length=100, nullable=False)
    role: str = Field(nullable=False)
    is_active: bool = Field(default=True)
    created_at: datetime = Field(
        default_factory=datetime.utcnow
    )
    updated_at: datetime = Field(
        default_factory=datetime.utcnow
    )
