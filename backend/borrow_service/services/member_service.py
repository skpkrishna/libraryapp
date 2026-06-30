"""Member business logic service."""

import uuid
from decimal import Decimal

from fastapi import HTTPException
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from borrow_service.models.borrow_record import BorrowRecord, BorrowStatus
from borrow_service.models.member import Member
from borrow_service.schemas.member import MemberCreate


class MemberService:
    """Handles member management operations."""

    def __init__(self, db: AsyncSession) -> None:
        self.db = db

    async def create_member(self, data: MemberCreate) -> Member:
        """Create a new member record.

        Raises 409 if email already exists.
        """
        member = Member(
            name=data.name,
            email=data.email,
        )
        self.db.add(member)
        try:
            await self.db.commit()
            await self.db.refresh(member)
        except IntegrityError:
            await self.db.rollback()
            raise HTTPException(
                status_code=409,
                detail={
                    "error": {
                        "code": "CONFLICT",
                        "message": f"A member with email '{data.email}' already exists",
                    }
                },
            )
        return member

    async def get_member(self, member_id: str) -> dict:
        """Retrieve member details including active borrow count and total outstanding fines.

        Raises 404 if member not found.
        """
        # Retrieve the member
        result = await self.db.execute(
            select(Member).where(Member.id == uuid.UUID(member_id))
        )
        member = result.scalar_one_or_none()
        if member is None:
            raise HTTPException(
                status_code=404,
                detail={
                    "error": {
                        "code": "NOT_FOUND",
                        "message": f"Member with id '{member_id}' was not found",
                    }
                },
            )

        # Count active borrows (status is active or overdue, i.e. not returned)
        active_count_result = await self.db.execute(
            select(func.count(BorrowRecord.id)).where(
                BorrowRecord.member_id == uuid.UUID(member_id),
                BorrowRecord.status != BorrowStatus.RETURNED,
            )
        )
        active_borrows_count = active_count_result.scalar_one()

        # Sum outstanding fines from non-returned records
        fines_result = await self.db.execute(
            select(func.coalesce(func.sum(BorrowRecord.fine_amount), Decimal("0.00"))).where(
                BorrowRecord.member_id == uuid.UUID(member_id),
                BorrowRecord.status != BorrowStatus.RETURNED,
            )
        )
        total_outstanding_fines = fines_result.scalar_one()

        return {
            "id": member.id,
            "name": member.name,
            "email": member.email,
            "active_borrows_count": active_borrows_count,
            "total_outstanding_fines": total_outstanding_fines,
            "created_at": member.created_at,
            "updated_at": member.updated_at,
        }

    async def list_members(
        self, page: int = 1, page_size: int = 20
    ) -> tuple[list[Member], int]:
        """Return a paginated list of members with total count.

        Clamps page_size to a maximum of 100.
        """
        # Clamp page_size
        page_size = min(page_size, 100)
        page_size = max(page_size, 1)
        page = max(page, 1)

        offset = (page - 1) * page_size

        # Get total count
        count_result = await self.db.execute(select(func.count(Member.id)))
        total_count = count_result.scalar_one()

        # Get items
        result = await self.db.execute(
            select(Member)
            .order_by(Member.created_at.desc())
            .offset(offset)
            .limit(page_size)
        )
        items = list(result.scalars().all())

        return items, total_count
