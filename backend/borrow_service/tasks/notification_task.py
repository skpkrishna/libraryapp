"""Due date notification background task.

Sends due date reminder notifications for active borrow records
with due dates within the next 2 days.
Requirements: 12.1, 12.2, 12.3, 12.4, 12.5
"""

import logging
from datetime import date, datetime, timedelta, timezone

from borrow_service.tasks.celery_app import celery_app

logger = logging.getLogger(__name__)


@celery_app.task(bind=True, max_retries=3, default_retry_delay=60)
def send_due_date_reminders(self):
    """Send due date reminder notifications.

    Runs daily. Identifies active BorrowRecords with due_date within
    the next 2 days (and not already overdue) and creates notification
    records for each.
    """
    import asyncio

    asyncio.run(_send_reminders_async())


async def _send_reminders_async():
    """Async implementation of the due date reminder logic."""
    from sqlalchemy import select
    from sqlalchemy.exc import IntegrityError

    from borrow_service.db.session import async_session_factory
    from borrow_service.models.borrow_record import BorrowRecord, BorrowStatus
    from borrow_service.models.notification import Notification

    now = datetime.now(timezone.utc)
    today = date.today()
    deadline = now + timedelta(days=2)

    async with async_session_factory() as session:
        # Query active records with due_date within next 2 days, not overdue
        # Requirement 12.2: due_date within next 2 days AND not already overdue
        result = await session.execute(
            select(BorrowRecord).where(
                BorrowRecord.status == BorrowStatus.ACTIVE,
                BorrowRecord.due_date <= deadline,
                BorrowRecord.due_date > now,  # not already past due
            )
        )
        records = result.scalars().all()

        created_count = 0
        skipped_count = 0

        for record in records:
            try:
                # Use a savepoint so individual failures don't roll back
                # previously created notifications in this session
                async with session.begin_nested():
                    notification = Notification(
                        member_id=record.member_id,
                        borrow_record_id=record.id,
                        book_title=f"Book {record.book_id}",
                        due_date=record.due_date,
                        notification_date=today,
                    )
                    session.add(notification)
                    # flush happens automatically at end of begin_nested()
                created_count += 1
            except IntegrityError:
                # Unique constraint violation — notification already exists
                # for this (borrow_record_id, notification_date) pair
                # Requirement 12.4: skip duplicates
                skipped_count += 1
                logger.debug(
                    "Notification already exists for record %s on %s",
                    record.id,
                    today,
                )
            except Exception as e:
                # Requirement 12.5: log failures for individual records
                # and continue processing
                logger.error(
                    "Failed to create notification for borrow record %s: %s",
                    record.id,
                    e,
                )

        # Commit all successfully created notifications
        await session.commit()

        logger.info(
            "Due date reminders: created=%d, skipped_duplicates=%d, total_eligible=%d",
            created_count,
            skipped_count,
            len(records),
        )
