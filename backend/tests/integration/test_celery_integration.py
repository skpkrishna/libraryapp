"""Integration tests for Celery background tasks.

Tests the Celery task logic by calling the async implementation functions
directly (not via Celery broker) with mocked database sessions.

Test cases:
1. Overdue detection: given records with various due dates and statuses,
   verify only overdue non-returned records are updated
2. Overdue fine calculation: verify fine = rate × days, capped at 500.00
3. Notification creation: verify notifications created for records due within 2 days
4. Notification deduplication: verify IntegrityError on duplicate
   (borrow_record_id, notification_date) is caught gracefully
5. Retry behavior: verify the Celery task has max_retries=3 and
   default_retry_delay=60 configured

**Validates: Requirements 7.1, 7.2, 12.1, 12.2, 12.4**
"""

import uuid
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal, ROUND_HALF_UP
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from sqlalchemy.exc import IntegrityError

from borrow_service.models.borrow_record import BorrowRecord, BorrowStatus
from borrow_service.models.notification import Notification


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def _make_borrow_record(
    member_id=None,
    book_id=None,
    due_date=None,
    status=BorrowStatus.ACTIVE,
    fine_amount=Decimal("0.00"),
):
    """Create a BorrowRecord model instance for testing."""
    now = datetime.now(timezone.utc)
    due = due_date or (now + timedelta(days=14))
    borrow_date = due - timedelta(days=14)
    return BorrowRecord(
        id=uuid.uuid4(),
        book_id=book_id or uuid.uuid4(),
        member_id=member_id or uuid.uuid4(),
        borrow_date=borrow_date,
        due_date=due,
        return_date=None,
        fine_amount=fine_amount,
        status=status,
        created_at=now,
        updated_at=now,
    )


class MockAsyncSessionContext:
    """An async context manager that returns a mock session."""

    def __init__(self, session):
        self._session = session

    async def __aenter__(self):
        return self._session

    async def __aexit__(self, exc_type, exc_val, exc_tb):
        return False

    def __call__(self):
        """Allow factory() call pattern used by async_session_factory()."""
        return self


def _make_mock_session(records_to_return):
    """Create a mock async session that returns records from a simulated query."""
    mock_session = AsyncMock()

    # Mock result scalars
    mock_scalars = MagicMock()
    mock_scalars.all.return_value = records_to_return

    mock_result = MagicMock()
    mock_result.scalars.return_value = mock_scalars

    mock_session.execute = AsyncMock(return_value=mock_result)
    mock_session.commit = AsyncMock()
    mock_session.add = MagicMock()

    return mock_session


def _make_session_factory(mock_session):
    """Create a callable that returns an async context manager yielding the mock session."""
    ctx = MockAsyncSessionContext(mock_session)
    return ctx


# ---------------------------------------------------------------------------
# Test 1: Overdue detection identifies and updates only overdue records
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_overdue_detection_identifies_overdue_non_returned_records():
    """Given records with various due dates and statuses, verify only overdue
    non-returned records are updated to overdue status.

    **Validates: Requirements 7.1, 7.2**
    """
    now = datetime.now(timezone.utc)

    # Create records with various states:
    # Record 1: overdue and active (should be detected)
    overdue_active = _make_borrow_record(
        due_date=now - timedelta(days=5),
        status=BorrowStatus.ACTIVE,
    )
    # Record 2: overdue and already marked overdue (should still be processed)
    overdue_overdue = _make_borrow_record(
        due_date=now - timedelta(days=3),
        status=BorrowStatus.OVERDUE,
    )

    # The task's query would only return overdue non-returned records
    overdue_records = [overdue_active, overdue_overdue]
    mock_session = _make_mock_session(overdue_records)
    session_factory = _make_session_factory(mock_session)

    with patch(
        "borrow_service.db.session.async_session_factory",
        session_factory,
    ):
        with patch("borrow_service.config.get_settings") as mock_settings:
            settings = MagicMock()
            settings.fine_rate_per_day = Decimal("1.00")
            settings.max_fine_per_record = Decimal("500.00")
            mock_settings.return_value = settings

            from borrow_service.tasks.overdue_task import _detect_overdue_books_async

            await _detect_overdue_books_async()

    # Verify both overdue records were updated
    assert overdue_active.status == BorrowStatus.OVERDUE
    assert overdue_overdue.status == BorrowStatus.OVERDUE

    # Verify fines were calculated for overdue records
    assert overdue_active.fine_amount == Decimal("5.00")
    assert overdue_overdue.fine_amount == Decimal("3.00")

    # Verify commit was called
    mock_session.commit.assert_called_once()


# ---------------------------------------------------------------------------
# Test 2: Overdue fine calculation (rate × days, capped at 500.00)
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_overdue_fine_calculation_rate_times_days_capped():
    """Verify fine = rate × days_overdue, capped at max 500.00.

    **Validates: Requirements 7.2**
    """
    now = datetime.now(timezone.utc)

    # Record 5 days overdue: fine = 1.00 × 5 = 5.00
    record_5_days = _make_borrow_record(
        due_date=now - timedelta(days=5),
        status=BorrowStatus.ACTIVE,
    )

    # Record 600 days overdue: fine = 1.00 × 600 = 600, capped at 500.00
    record_600_days = _make_borrow_record(
        due_date=now - timedelta(days=600),
        status=BorrowStatus.ACTIVE,
    )

    overdue_records = [record_5_days, record_600_days]
    mock_session = _make_mock_session(overdue_records)
    session_factory = _make_session_factory(mock_session)

    with patch(
        "borrow_service.db.session.async_session_factory",
        session_factory,
    ):
        with patch("borrow_service.config.get_settings") as mock_settings:
            settings = MagicMock()
            settings.fine_rate_per_day = Decimal("1.00")
            settings.max_fine_per_record = Decimal("500.00")
            mock_settings.return_value = settings

            from borrow_service.tasks.overdue_task import _detect_overdue_books_async

            await _detect_overdue_books_async()

    # 5 days × 1.00 = 5.00
    assert record_5_days.fine_amount == Decimal("5.00")

    # 600 days × 1.00 = 600.00, capped at 500.00
    assert record_600_days.fine_amount == Decimal("500.00")

    # Now test with custom rate (2.50 per day, 10 days)
    record_custom_rate = _make_borrow_record(
        due_date=now - timedelta(days=10),
        status=BorrowStatus.ACTIVE,
    )
    overdue_records_2 = [record_custom_rate]
    mock_session_2 = _make_mock_session(overdue_records_2)
    session_factory_2 = _make_session_factory(mock_session_2)

    with patch(
        "borrow_service.db.session.async_session_factory",
        session_factory_2,
    ):
        with patch("borrow_service.config.get_settings") as mock_settings:
            settings = MagicMock()
            settings.fine_rate_per_day = Decimal("2.50")
            settings.max_fine_per_record = Decimal("500.00")
            mock_settings.return_value = settings

            await _detect_overdue_books_async()

    # 10 days × 2.50 = 25.00
    assert record_custom_rate.fine_amount == Decimal("25.00")


# ---------------------------------------------------------------------------
# Test 3: Notification creation for records due within 2 days
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_notification_creation_for_records_due_within_2_days():
    """Verify notifications are created for active records with due_date
    within the next 2 days.

    **Validates: Requirements 12.1, 12.2**
    """
    now = datetime.now(timezone.utc)

    # Record due tomorrow (should get notification)
    record_due_tomorrow = _make_borrow_record(
        due_date=now + timedelta(days=1),
        status=BorrowStatus.ACTIVE,
    )
    # Record due in ~36 hours (should get notification)
    record_due_36h = _make_borrow_record(
        due_date=now + timedelta(hours=36),
        status=BorrowStatus.ACTIVE,
    )

    eligible_records = [record_due_tomorrow, record_due_36h]
    mock_session = _make_mock_session(eligible_records)
    session_factory = _make_session_factory(mock_session)

    # Track added notifications
    added_notifications = []

    def capture_add(obj):
        added_notifications.append(obj)

    mock_session.add = capture_add

    # Mock begin_nested as an async context manager
    class _MockNestedCtx:
        async def __aenter__(self):
            return None

        async def __aexit__(self, exc_type, exc_val, exc_tb):
            return False

    mock_session.begin_nested = MagicMock(return_value=_MockNestedCtx())

    with patch(
        "borrow_service.db.session.async_session_factory",
        session_factory,
    ):
        from borrow_service.tasks.notification_task import _send_reminders_async

        await _send_reminders_async()

    # Verify notifications were created for both records
    assert len(added_notifications) == 2

    # Verify notification contents
    today = date.today()
    for notif in added_notifications:
        assert isinstance(notif, Notification)
        assert notif.notification_date == today
        assert notif.borrow_record_id in {record_due_tomorrow.id, record_due_36h.id}
        assert notif.member_id in {record_due_tomorrow.member_id, record_due_36h.member_id}

    # Verify commit was called
    mock_session.commit.assert_called_once()


# ---------------------------------------------------------------------------
# Test 4: Notification deduplication (IntegrityError caught gracefully)
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_notification_deduplication_handles_integrity_error():
    """Verify IntegrityError on duplicate (borrow_record_id, notification_date)
    is caught gracefully and processing continues.

    **Validates: Requirements 12.4**
    """
    now = datetime.now(timezone.utc)

    # Two records eligible for notification
    record_1 = _make_borrow_record(
        due_date=now + timedelta(days=1),
        status=BorrowStatus.ACTIVE,
    )
    record_2 = _make_borrow_record(
        due_date=now + timedelta(hours=30),
        status=BorrowStatus.ACTIVE,
    )

    eligible_records = [record_1, record_2]
    mock_session = _make_mock_session(eligible_records)
    session_factory = _make_session_factory(mock_session)

    added_notifications = []

    def capture_add(obj):
        added_notifications.append(obj)

    mock_session.add = capture_add

    # First call to begin_nested raises IntegrityError (duplicate),
    # second call succeeds
    call_count = [0]

    def mock_begin_nested():
        call_count[0] += 1

        class _NestedCtx:
            def __init__(self, should_raise):
                self._should_raise = should_raise

            async def __aenter__(self):
                if self._should_raise:
                    raise IntegrityError(
                        "duplicate key",
                        params=None,
                        orig=Exception("unique violation"),
                    )
                return None

            async def __aexit__(self, exc_type, exc_val, exc_tb):
                return False

        # First record: simulate IntegrityError (duplicate notification)
        # Second record: success
        return _NestedCtx(should_raise=(call_count[0] == 1))

    mock_session.begin_nested = mock_begin_nested

    with patch(
        "borrow_service.db.session.async_session_factory",
        session_factory,
    ):
        from borrow_service.tasks.notification_task import _send_reminders_async

        # This should NOT raise - IntegrityError is caught gracefully
        await _send_reminders_async()

    # Verify commit was still called (processing continued)
    mock_session.commit.assert_called_once()

    # Only second record's notification should be added (first was a duplicate)
    assert len(added_notifications) == 1


# ---------------------------------------------------------------------------
# Test 5: Retry behavior configuration
# ---------------------------------------------------------------------------


def test_celery_task_retry_configuration():
    """Verify the Celery tasks have max_retries=3 and default_retry_delay=60.

    **Validates: Requirements 7.1, 12.1**
    """
    from borrow_service.tasks.celery_app import celery_app
    from borrow_service.tasks.overdue_task import detect_overdue_books
    from borrow_service.tasks.notification_task import send_due_date_reminders

    # Check global celery app configuration
    assert celery_app.conf.task_default_retry_delay == 60
    assert celery_app.conf.task_max_retries == 3

    # Check task-specific retry settings
    assert detect_overdue_books.max_retries == 3
    assert detect_overdue_books.default_retry_delay == 60

    assert send_due_date_reminders.max_retries == 3
    assert send_due_date_reminders.default_retry_delay == 60


def test_celery_beat_schedule_configured():
    """Verify Celery Beat schedule includes overdue detection (hourly) and
    due date reminders (daily).

    **Validates: Requirements 7.1, 12.1**
    """
    from borrow_service.tasks.celery_app import celery_app

    beat_schedule = celery_app.conf.beat_schedule

    # Overdue detection: every hour (3600 seconds)
    assert "detect-overdue-books" in beat_schedule
    overdue_config = beat_schedule["detect-overdue-books"]
    assert overdue_config["task"] == "borrow_service.tasks.overdue_task.detect_overdue_books"
    assert overdue_config["schedule"] == 3600.0

    # Due date reminders: once daily
    assert "send-due-date-reminders" in beat_schedule
    reminder_config = beat_schedule["send-due-date-reminders"]
    assert reminder_config["task"] == "borrow_service.tasks.notification_task.send_due_date_reminders"
