"""Overdue detection background task.

Runs every hour via Celery Beat to identify overdue borrow records,
update their status, and calculate fines.

Requirements: 7.1, 7.2, 7.3, 7.4, 7.5, 7.6
"""

import logging
from datetime import datetime, timezone
from decimal import Decimal, ROUND_HALF_UP

from borrow_service.tasks.celery_app import celery_app

logger = logging.getLogger(__name__)


@celery_app.task(bind=True, max_retries=3, default_retry_delay=60)
def detect_overdue_books(self):
    """Detect overdue books and calculate fines.

    Runs every hour (configured in Celery Beat).
    Queries BorrowRecords where due_date < now AND status != returned.
    Updates status to overdue and calculates fines.

    On failure, retries up to 3 times with 60-second delay (Requirement 7.6).
    """
    import asyncio

    try:
        asyncio.run(_detect_overdue_books_async())
    except Exception as exc:
        logger.error(f"Overdue detection task failed: {exc}")
        raise self.retry(exc=exc)


async def _detect_overdue_books_async():
    """Async implementation of overdue detection logic."""
    from sqlalchemy import select

    from borrow_service.config import get_settings
    from borrow_service.db.session import async_session_factory
    from borrow_service.models.borrow_record import BorrowRecord, BorrowStatus

    settings = get_settings()
    now = datetime.now(timezone.utc)

    async with async_session_factory() as session:
        # Query all overdue records: due_date < now AND status != returned
        # (Requirement 7.2)
        result = await session.execute(
            select(BorrowRecord).where(
                BorrowRecord.due_date < now,
                BorrowRecord.status != BorrowStatus.RETURNED,
            )
        )
        records = result.scalars().all()

        updated_count = 0
        for record in records:
            # Update status to overdue
            record.status = BorrowStatus.OVERDUE

            # Calculate fine: rate_per_day × complete_calendar_days_past_due
            # (Requirement 7.3, 7.4)
            days_overdue = (now - record.due_date).days
            if days_overdue > 0:
                fine = settings.fine_rate_per_day * days_overdue
                # Cap at max_fine_per_record (default 500.00) (Requirement 7.4)
                fine = min(fine, settings.max_fine_per_record)
                # Round to 2 decimal places (Requirement 7.3)
                record.fine_amount = Decimal(str(fine)).quantize(
                    Decimal("0.01"), rounding=ROUND_HALF_UP
                )

            record.updated_at = now
            updated_count += 1

        await session.commit()
        logger.info(f"Overdue detection complete: processed {updated_count} overdue records")
