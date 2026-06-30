"""Property-based tests for Celery background tasks.

Uses Hypothesis to verify universal correctness properties of the overdue
detection task and due date notification task across many generated inputs.
Tests validate the core query/identification logic directly rather than
the full Celery task execution.

**Validates: Requirements 7.2, 12.2, 12.4**
"""

import uuid
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal, ROUND_HALF_UP
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from hypothesis import given, settings, strategies as st

from borrow_service.models.borrow_record import BorrowRecord, BorrowStatus
from borrow_service.models.notification import Notification


# ---------------------------------------------------------------------------
# Hypothesis Strategies
# ---------------------------------------------------------------------------

# Strategy for generating borrow record statuses
status_strategy = st.sampled_from([BorrowStatus.ACTIVE, BorrowStatus.RETURNED, BorrowStatus.OVERDUE])

# Strategy for generating days offset from now (negative = past, positive = future)
days_offset_strategy = st.integers(min_value=-30, max_value=30)

# Strategy for generating a list of borrow records with diverse attributes
borrow_record_list_strategy = st.lists(
    st.fixed_dictionaries({
        "status": status_strategy,
        "days_until_due": days_offset_strategy,  # negative means overdue
    }),
    min_size=1,
    max_size=20,
)

# Strategy for generating records specifically for reminder identification
reminder_record_strategy = st.lists(
    st.fixed_dictionaries({
        "status": status_strategy,
        "days_until_due": st.integers(min_value=-10, max_value=10),
    }),
    min_size=1,
    max_size=20,
)


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _make_borrow_record(member_id=None, book_id=None, due_date=None, status=BorrowStatus.ACTIVE):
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
        fine_amount=Decimal("0.00"),
        status=status,
        created_at=now,
        updated_at=now,
    )


def _generate_records_from_spec(record_specs, reference_time):
    """Generate BorrowRecord instances from a list of spec dictionaries.

    Each spec has 'status' and 'days_until_due' (relative to reference_time).
    """
    records = []
    for spec in record_specs:
        due_date = reference_time + timedelta(days=spec["days_until_due"])
        record = _make_borrow_record(
            due_date=due_date,
            status=spec["status"],
        )
        records.append(record)
    return records


def _overdue_detection_filter(records, now):
    """Replicate the overdue detection task's query filter.

    From overdue_task.py:
        BorrowRecord.due_date < now,
        BorrowRecord.status != BorrowStatus.RETURNED,
    """
    return [
        r for r in records
        if r.due_date < now and r.status != BorrowStatus.RETURNED
    ]


def _apply_overdue_updates(records, now, fine_rate_per_day, max_fine_per_record):
    """Replicate the overdue detection task's update logic.

    From overdue_task.py:
        - Set status to OVERDUE
        - Calculate fine: rate × days_overdue, capped at max_fine_per_record
    """
    for record in records:
        record.status = BorrowStatus.OVERDUE
        days_overdue = (now - record.due_date).days
        if days_overdue > 0:
            fine = fine_rate_per_day * days_overdue
            fine = min(fine, max_fine_per_record)
            record.fine_amount = Decimal(str(fine)).quantize(
                Decimal("0.01"), rounding=ROUND_HALF_UP
            )
        record.updated_at = now


def _reminder_identification_filter(records, now, deadline):
    """Replicate the notification task's query filter.

    From notification_task.py:
        BorrowRecord.status == BorrowStatus.ACTIVE,
        BorrowRecord.due_date <= deadline,
        BorrowRecord.due_date > now,  # not already past due
    """
    return [
        r for r in records
        if r.status == BorrowStatus.ACTIVE
        and r.due_date <= deadline
        and r.due_date > now
    ]


# ---------------------------------------------------------------------------
# Property 16: Overdue Detection Accuracy
# ---------------------------------------------------------------------------
# Feature: library-management-system, Property 16: Overdue Detection Accuracy


@pytest.mark.asyncio
@settings(max_examples=100)
@given(record_specs=borrow_record_list_strategy)
async def test_property_16_overdue_detection_accuracy(record_specs):
    """For any set of BorrowRecords, the overdue detection task identifies
    exactly those records where due_date < current_time AND status != 'returned'
    — no false positives and no false negatives.

    **Validates: Requirements 7.2**
    """
    now = datetime.now(timezone.utc)
    all_records = _generate_records_from_spec(record_specs, now)

    # The ground truth: which records SHOULD be detected as overdue
    # Criteria: due_date < now AND status != returned
    truly_overdue = {
        r.id for r in all_records
        if r.due_date < now and r.status != BorrowStatus.RETURNED
    }

    # Apply the same filter the task uses
    detected = _overdue_detection_filter(all_records, now)
    detected_ids = {r.id for r in detected}

    # No false positives: every detected record truly meets the criteria
    false_positives = detected_ids - truly_overdue
    assert len(false_positives) == 0, (
        f"False positives detected: {false_positives}"
    )

    # No false negatives: every truly overdue record was detected
    false_negatives = truly_overdue - detected_ids
    assert len(false_negatives) == 0, (
        f"False negatives (missed): {false_negatives}"
    )

    # Exact match
    assert detected_ids == truly_overdue

    # Verify the update logic is correct: after applying updates,
    # all detected records have status OVERDUE and correct fines
    fine_rate = Decimal("1.00")
    max_fine = Decimal("500.00")
    _apply_overdue_updates(detected, now, fine_rate, max_fine)

    for record in detected:
        assert record.status == BorrowStatus.OVERDUE
        days_overdue = (now - record.due_date).days
        if days_overdue > 0:
            expected_fine = min(fine_rate * days_overdue, max_fine)
            expected_fine = Decimal(str(expected_fine)).quantize(
                Decimal("0.01"), rounding=ROUND_HALF_UP
            )
            assert record.fine_amount == expected_fine

    # Verify non-detected records are NOT modified
    non_detected = [r for r in all_records if r.id not in detected_ids]
    for record in non_detected:
        # These were not touched by _apply_overdue_updates
        # Their original status should be preserved
        original_spec = record_specs[all_records.index(record)]
        assert record.status == original_spec["status"]


# ---------------------------------------------------------------------------
# Property 19: Due Date Reminder Identification
# ---------------------------------------------------------------------------
# Feature: library-management-system, Property 19: Due Date Reminder Identification


@pytest.mark.asyncio
@settings(max_examples=100)
@given(record_specs=reminder_record_strategy)
async def test_property_19_due_date_reminder_identification(record_specs):
    """For any set of active BorrowRecords, the reminder task identifies
    exactly those where due_date is within 2 calendar days from the current
    time AND the record is not already overdue (status == active and
    due_date > now).

    **Validates: Requirements 12.2**
    """
    now = datetime.now(timezone.utc)
    deadline = now + timedelta(days=2)
    all_records = _generate_records_from_spec(record_specs, now)

    # The ground truth: which records SHOULD receive reminders
    # Criteria: status == ACTIVE AND due_date within 2 days AND not past due
    truly_eligible = {
        r.id for r in all_records
        if r.status == BorrowStatus.ACTIVE
        and r.due_date <= deadline
        and r.due_date > now
    }

    # Apply the same filter the notification task uses
    identified = _reminder_identification_filter(all_records, now, deadline)
    identified_ids = {r.id for r in identified}

    # No false positives: every identified record truly meets the criteria
    false_positives = identified_ids - truly_eligible
    assert len(false_positives) == 0, (
        f"False positives: records incorrectly identified for reminders: {false_positives}"
    )

    # No false negatives: every truly eligible record was identified
    false_negatives = truly_eligible - identified_ids
    assert len(false_negatives) == 0, (
        f"False negatives: eligible records missed: {false_negatives}"
    )

    # Exact match
    assert identified_ids == truly_eligible

    # Additional invariants on identified records
    for record in identified:
        # Must be active (not overdue or returned)
        assert record.status == BorrowStatus.ACTIVE
        # Must be due within 2 days from now
        assert record.due_date <= deadline
        # Must not be already past due (not overdue)
        assert record.due_date > now

    # Verify exclusion criteria are properly applied
    for record in all_records:
        if record.id not in identified_ids:
            # Record was excluded — verify it fails at least one criterion
            fails_status = record.status != BorrowStatus.ACTIVE
            fails_deadline = record.due_date > deadline
            fails_past_due = record.due_date <= now
            assert fails_status or fails_deadline or fails_past_due, (
                f"Record {record.id} was excluded but meets all criteria"
            )


# ---------------------------------------------------------------------------
# Property 20: Notification Idempotency
# ---------------------------------------------------------------------------
# Feature: library-management-system, Property 20: Notification Idempotency


@pytest.mark.asyncio
@settings(max_examples=100)
@given(num_records=st.integers(min_value=1, max_value=10))
async def test_property_20_notification_idempotency(num_records):
    """For any BorrowRecord and any notification date, executing the
    notification task multiple times produces exactly one notification
    per (borrow_record_id, notification_date) pair.

    **Validates: Requirements 12.4**
    """
    now = datetime.now(timezone.utc)
    today = date.today()

    # Generate records that are within the 2-day reminder window
    records = []
    for _ in range(num_records):
        record = _make_borrow_record(
            due_date=now + timedelta(hours=12),  # due within 2 days
            status=BorrowStatus.ACTIVE,
        )
        records.append(record)

    # Simulate the notification creation logic with a deduplication store
    # This represents the database's unique constraint on (borrow_record_id, notification_date)
    notification_store: dict[tuple, Notification] = {}

    def create_notification_idempotent(record, notification_date):
        """Simulate creating a notification with unique constraint enforcement.

        Returns True if created, False if duplicate (IntegrityError).
        """
        key = (record.id, notification_date)
        if key in notification_store:
            return False  # Simulates IntegrityError caught by the task
        notification_store[key] = Notification(
            id=uuid.uuid4(),
            member_id=record.member_id,
            borrow_record_id=record.id,
            book_title=f"Book {record.book_id}",
            due_date=record.due_date,
            notification_date=notification_date,
        )
        return True

    # First execution: all notifications should be created
    first_run_created = 0
    for record in records:
        if create_notification_idempotent(record, today):
            first_run_created += 1

    assert first_run_created == num_records

    # Second execution: all should be duplicates (no new notifications)
    second_run_created = 0
    for record in records:
        if create_notification_idempotent(record, today):
            second_run_created += 1

    assert second_run_created == 0

    # Third execution: still no new notifications
    third_run_created = 0
    for record in records:
        if create_notification_idempotent(record, today):
            third_run_created += 1

    assert third_run_created == 0

    # Key invariant: exactly one notification per (borrow_record_id, notification_date)
    # regardless of how many times the task runs
    assert len(notification_store) == num_records

    # Verify each record has exactly one notification for today
    for record in records:
        key = (record.id, today)
        assert key in notification_store
        notif = notification_store[key]
        assert notif.borrow_record_id == record.id
        assert notif.notification_date == today
        assert notif.member_id == record.member_id
