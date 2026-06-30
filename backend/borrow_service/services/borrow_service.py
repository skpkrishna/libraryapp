"""Borrow business logic service.

Handles book borrowing, returning, and borrow record queries with
distributed locking, gRPC-based availability checks, eligibility
enforcement, and fine calculation.
"""

import uuid
from datetime import datetime, timedelta, timezone
from decimal import Decimal

from fastapi import HTTPException
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from borrow_service.config import get_settings
from borrow_service.grpc_client.client import BookServiceClient, BookServiceUnavailable
from borrow_service.models.borrow_record import BorrowRecord, BorrowStatus
from borrow_service.services.lock_service import DistributedLockService


class BorrowService:
    """Manages book borrow/return lifecycle with concurrency control."""

    def __init__(
        self,
        db: AsyncSession,
        lock_service: DistributedLockService,
        grpc_client: BookServiceClient,
    ) -> None:
        self.db = db
        self.lock_service = lock_service
        self.grpc_client = grpc_client
        self.settings = get_settings()

    async def borrow_book(self, member_id: str, book_id: str) -> BorrowRecord:
        """Borrow a book for a member.

        Acquires a distributed lock, verifies availability via gRPC,
        checks member eligibility, decrements the book quantity, and
        creates a BorrowRecord with a 14-day due date.

        Raises:
            HTTPException 503: Lock timeout or gRPC failure.
            HTTPException 404: Book not found.
            HTTPException 409: Book unavailable or duplicate borrow.
            HTTPException 403: Borrow limit reached or fine threshold exceeded.
        """
        # 1. Acquire distributed lock on book
        lock_id = await self.lock_service.acquire(f"book:{book_id}")
        if lock_id is None:
            raise HTTPException(status_code=503, detail="Service temporarily busy")

        try:
            # 2. Check availability via gRPC
            try:
                available_qty, found = await self.grpc_client.check_availability(book_id)
            except BookServiceUnavailable:
                raise HTTPException(status_code=503, detail="Book service unavailable")

            if not found:
                raise HTTPException(status_code=404, detail="Book not found")
            if available_qty <= 0:
                raise HTTPException(status_code=409, detail="Book unavailable")

            # 3. Check eligibility
            # 3a. Max concurrent borrows
            active_count = await self._count_active_borrows(member_id)
            if active_count >= self.settings.max_concurrent_borrows:
                raise HTTPException(status_code=403, detail="Borrowing limit reached")

            # 3b. Fine threshold
            total_fines = await self._total_outstanding_fines(member_id)
            if total_fines >= self.settings.fine_blocking_threshold:
                raise HTTPException(
                    status_code=403,
                    detail=f"Outstanding fines ({total_fines}) exceed threshold",
                )

            # 3c. Duplicate borrow check
            duplicate = await self._check_duplicate_borrow(member_id, book_id)
            if duplicate:
                raise HTTPException(status_code=409, detail="Duplicate borrow")

            # 4. Decrement quantity via gRPC
            try:
                _, success, error_msg = await self.grpc_client.decrement_quantity(book_id)
            except BookServiceUnavailable:
                raise HTTPException(status_code=503, detail="Book service unavailable")

            if not success:
                raise HTTPException(status_code=409, detail=error_msg or "Book unavailable")

            # 5. Create BorrowRecord
            now = datetime.utcnow()
            record = BorrowRecord(
                book_id=uuid.UUID(book_id),
                member_id=uuid.UUID(member_id),
                borrow_date=now,
                due_date=now + timedelta(days=self.settings.borrow_duration_days),
                status=BorrowStatus.ACTIVE,
                fine_amount=Decimal("0.00"),
            )
            self.db.add(record)
            await self.db.commit()
            await self.db.refresh(record)
            return record
        finally:
            # 6. Always release lock
            await self.lock_service.release(f"book:{book_id}", lock_id)

    async def return_book(self, borrow_record_id: str, member_id: str) -> BorrowRecord:
        """Return a borrowed book.

        Validates ownership, marks the record as returned, calculates
        overdue fines, and increments book quantity via gRPC. Rolls back
        on gRPC failure.

        Raises:
            HTTPException 400: Invalid borrow record or already returned.
            HTTPException 403: Member does not own this borrow record.
            HTTPException 503: gRPC failure during quantity increment.
        """
        # Get borrow record
        result = await self.db.execute(
            select(BorrowRecord).where(BorrowRecord.id == uuid.UUID(borrow_record_id))
        )
        record = result.scalar_one_or_none()

        if record is None or record.status == BorrowStatus.RETURNED:
            raise HTTPException(status_code=400, detail="Invalid borrow record")

        # Check ownership
        if str(record.member_id) != member_id:
            raise HTTPException(status_code=403, detail="Forbidden")

        # Mark returned and calculate fine
        now = datetime.utcnow()
        record.status = BorrowStatus.RETURNED
        record.return_date = now

        # Calculate fine if overdue
        if now > record.due_date:
            days_overdue = (now - record.due_date).days
            fine = min(
                self.settings.fine_rate_per_day * days_overdue,
                self.settings.max_fine_per_record,
            )
            record.fine_amount = Decimal(str(round(fine, 2)))

        record.updated_at = now

        # Increment quantity via gRPC
        try:
            await self.grpc_client.increment_quantity(str(record.book_id))
        except BookServiceUnavailable:
            # Rollback status change on gRPC failure
            record.status = BorrowStatus.ACTIVE
            record.return_date = None
            record.fine_amount = Decimal("0.00")
            record.updated_at = record.updated_at  # keep original
            raise HTTPException(status_code=503, detail="Book service unavailable")

        await self.db.commit()
        await self.db.refresh(record)
        return record

    async def list_borrows(
        self, member_id: str | None = None, page: int = 1, page_size: int = 20
    ) -> tuple[list[BorrowRecord], int]:
        """Return a paginated list of borrow records.

        Optionally filtered by member_id. Clamps page_size to 1-100.
        """
        page_size = min(max(page_size, 1), 100)
        page = max(page, 1)
        offset = (page - 1) * page_size

        query = select(BorrowRecord)
        count_query = select(func.count(BorrowRecord.id))

        if member_id:
            member_uuid = uuid.UUID(member_id)
            query = query.where(BorrowRecord.member_id == member_uuid)
            count_query = count_query.where(BorrowRecord.member_id == member_uuid)

        total = (await self.db.execute(count_query)).scalar_one()
        items = list(
            (
                await self.db.execute(
                    query.order_by(BorrowRecord.borrow_date.desc())
                    .offset(offset)
                    .limit(page_size)
                )
            )
            .scalars()
            .all()
        )

        return items, total

    async def get_borrow(self, borrow_record_id: str) -> BorrowRecord:
        """Retrieve a single borrow record by ID.

        Raises:
            HTTPException 404: Borrow record not found.
        """
        result = await self.db.execute(
            select(BorrowRecord).where(BorrowRecord.id == uuid.UUID(borrow_record_id))
        )
        record = result.scalar_one_or_none()
        if record is None:
            raise HTTPException(status_code=404, detail="Borrow record not found")
        return record

    # ── Private helpers ─────────────────────────────────────────────────

    async def _count_active_borrows(self, member_id: str) -> int:
        """Count non-returned borrow records for a member."""
        result = await self.db.execute(
            select(func.count(BorrowRecord.id)).where(
                BorrowRecord.member_id == uuid.UUID(member_id),
                BorrowRecord.status != BorrowStatus.RETURNED,
            )
        )
        return result.scalar_one()

    async def _total_outstanding_fines(self, member_id: str) -> Decimal:
        """Sum fine_amount for all non-returned borrow records of a member."""
        result = await self.db.execute(
            select(
                func.coalesce(func.sum(BorrowRecord.fine_amount), Decimal("0.00"))
            ).where(
                BorrowRecord.member_id == uuid.UUID(member_id),
                BorrowRecord.status != BorrowStatus.RETURNED,
            )
        )
        return result.scalar_one()

    async def _check_duplicate_borrow(self, member_id: str, book_id: str) -> bool:
        """Check if the member already has an active borrow for this book."""
        result = await self.db.execute(
            select(func.count(BorrowRecord.id)).where(
                BorrowRecord.member_id == uuid.UUID(member_id),
                BorrowRecord.book_id == uuid.UUID(book_id),
                BorrowRecord.status != BorrowStatus.RETURNED,
            )
        )
        return result.scalar_one() > 0
