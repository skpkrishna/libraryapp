"""Initial create tables for Borrow Service.

Revision ID: 0001
Revises: None
Create Date: 2025-01-01 00:00:00.000000+00:00

"""
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

# revision identifiers, used by Alembic.
revision: str = "0001"
down_revision: Union[str, None] = None
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Create members, borrow_records, and notifications tables."""
    op.create_table(
        "members",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("name", sa.String(length=100), nullable=False),
        sa.Column("email", sa.String(length=254), nullable=False),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.Column("updated_at", sa.DateTime(), nullable=False),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("email"),
    )
    op.create_index(op.f("ix_members_email"), "members", ["email"], unique=True)

    op.create_table(
        "borrow_records",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("book_id", sa.Uuid(), nullable=False),
        sa.Column("member_id", sa.Uuid(), nullable=False),
        sa.Column("borrow_date", sa.DateTime(), nullable=False),
        sa.Column("due_date", sa.DateTime(), nullable=False),
        sa.Column("return_date", sa.DateTime(), nullable=True),
        sa.Column("fine_amount", sa.Numeric(), nullable=False),
        sa.Column("status", sa.String(), nullable=False),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.Column("updated_at", sa.DateTime(), nullable=False),
        sa.ForeignKeyConstraint(["member_id"], ["members.id"]),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        op.f("ix_borrow_records_book_id"), "borrow_records", ["book_id"]
    )
    op.create_index(
        op.f("ix_borrow_records_member_id"), "borrow_records", ["member_id"]
    )

    op.create_table(
        "notifications",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("member_id", sa.Uuid(), nullable=False),
        sa.Column("borrow_record_id", sa.Uuid(), nullable=False),
        sa.Column("book_title", sa.String(), nullable=False),
        sa.Column("due_date", sa.DateTime(), nullable=False),
        sa.Column("notification_date", sa.Date(), nullable=False),
        sa.Column("is_read", sa.Boolean(), nullable=False),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.ForeignKeyConstraint(["borrow_record_id"], ["borrow_records.id"]),
        sa.ForeignKeyConstraint(["member_id"], ["members.id"]),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("borrow_record_id", "notification_date"),
    )
    op.create_index(
        op.f("ix_notifications_member_id"), "notifications", ["member_id"]
    )


def downgrade() -> None:
    """Drop notifications, borrow_records, and members tables."""
    op.drop_index(op.f("ix_notifications_member_id"), table_name="notifications")
    op.drop_table("notifications")
    op.drop_index(
        op.f("ix_borrow_records_member_id"), table_name="borrow_records"
    )
    op.drop_index(
        op.f("ix_borrow_records_book_id"), table_name="borrow_records"
    )
    op.drop_table("borrow_records")
    op.drop_index(op.f("ix_members_email"), table_name="members")
    op.drop_table("members")
