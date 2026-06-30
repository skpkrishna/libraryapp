"""Property-based tests for Borrow and Return operations.

Uses Hypothesis to verify universal correctness properties across many inputs.
Tests use mocked DB sessions, lock service, and gRPC client for isolation.

**Validates: Requirements 5.2, 5.4, 5.9, 5.10, 6.1, 6.3, 6.6, 7.3, 7.4, 13.4**
"""

import uuid
from datetime import datetime, timedelta, timezone
from decimal import Decimal
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from hypothesis import given, settings, strategies as st

from borrow_service.models.borrow_record import BorrowRecord, BorrowStatus
from borrow_service.services.borrow_service import BorrowService


# ---------------------------------------------------------------------------
# Hypothesis Strategies
# ---------------------------------------------------------------------------

uuid_strategy = st.builds(lambda: str(uuid.uuid4()))

# Strategy for available quantity (book available for borrowing)
available_qty_strategy = st.integers(min_value=1, max_value=100)

# Strategy for days overdue (1 to 1000)
days_overdue_strategy = st.integers(min_value=1, max_value=1000)


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def _make_mock_lock_service():
    """Create a mock DistributedLockService that always succeeds."""
    lock_service = AsyncMock()
    lock_service.acquire = AsyncMock(return_value="mock-lock-id-123")
    lock_service.release = AsyncMock(return_value=True)
    return lock_service


def _make_mock_grpc_client(available_qty=5):
    """Create a mock BookServiceClient with configurable availability."""
    grpc_client = AsyncMock()
    grpc_client.check_availability = AsyncMock(return_value=(available_qty, True))
    grpc_client.decrement_quantity = AsyncMock(
        return_value=(available_qty - 1, True, "")
    )
    grpc_client.increment_quantity = AsyncMock(
        return_value=(available_qty + 1, True, "")
    )
    return grpc_client


def _make_mock_db_for_borrow(active_count=0, total_fines=Decimal("0.00"), has_duplicate=False):
    """Create a mock async DB session for borrow operations.

    Mocks the three eligibility-check execute calls and the commit/refresh.
    """
    mock_session = AsyncMock()
    mock_session.add = MagicMock()
    mock_session.commit = AsyncMock()

    # The refresh call captures the record added to the session
    async def _refresh(record):
        pass  # record already has all fields set

    mock_session.refresh = AsyncMock(side_effect=_refresh)

    # Three execute calls for eligibility checks:
    # 1. _count_active_borrows -> returns active_count
    # 2. _total_outstanding_fines -> returns total_fines
    # 3. _check_duplicate_borrow -> returns 1 if duplicate, 0 otherwise
    count_result = MagicMock()
    count_result.scalar_one.return_value = active_count

    fines_result = MagicMock()
    fines_result.scalar_one.return_value = total_fines

    dup_result = MagicMock()
    dup_result.scalar_one.return_value = 1 if has_duplicate else 0

    mock_session.execute = AsyncMock(
        side_effect=[count_result, fines_result, dup_result]
    )

    return mock_session


def _make_mock_db_for_return(record):
    """Create a mock async DB session for return operations."""
    mock_session = AsyncMock()
    mock_session.commit = AsyncMock()

    async def _refresh(r):
        pass

    mock_session.refresh = AsyncMock(side_effect=_refresh)

    # Single execute call: select BorrowRecord by id
    result_mock = MagicMock()
    result_mock.scalar_one_or_none.return_value = record

    mock_session.execute = AsyncMock(return_value=result_mock)

    return mock_session


def _make_borrow_record(
    member_id, book_id, borrow_date=None, due_date=None, status=BorrowStatus.ACTIVE
):
    """Create a BorrowRecord model instance for testing."""
    now = borrow_date or datetime.now(timezone.utc)
    due = due_date or (now + timedelta(days=14))
    return BorrowRecord(
        id=uuid.uuid4(),
        book_id=uuid.UUID(book_id) if isinstance(book_id, str) else book_id,
        member_id=uuid.UUID(member_id) if isinstance(member_id, str) else member_id,
        borrow_date=now,
        due_date=due,
        return_date=None,
        fine_amount=Decimal("0.00"),
        status=status,
        created_at=now,
        updated_at=now,
    )


# ---------------------------------------------------------------------------
# Mock settings
# ---------------------------------------------------------------------------

MOCK_SETTINGS = MagicMock()
MOCK_SETTINGS.max_concurrent_borrows = 5
MOCK_SETTINGS.borrow_duration_days = 14
MOCK_SETTINGS.fine_rate_per_day = Decimal("1.00")
MOCK_SETTINGS.max_fine_per_record = Decimal("500.00")
MOCK_SETTINGS.fine_blocking_threshold = Decimal("50.00")


# ---------------------------------------------------------------------------
# Property 10: Borrow Operation Record Correctness
# ---------------------------------------------------------------------------
# Feature: library-management-system, Property 10: Borrow Operation Record Correctness


@pytest.mark.asyncio
@settings(max_examples=100)
@given(available_qty=available_qty_strategy)
async def test_property_10_borrow_record_correctness(available_qty):
    """For any eligible member and any available book, a successful borrow
    operation creates a BorrowRecord with the correct book_id, member_id,
    borrow_date, due_date = borrow_date + 14 days, status 'active', and
    fine_amount 0.00.

    **Validates: Requirements 5.2, 5.4**
    """
    member_id = str(uuid.uuid4())
    book_id = str(uuid.uuid4())

    mock_db = _make_mock_db_for_borrow(active_count=0, total_fines=Decimal("0.00"))
    mock_lock = _make_mock_lock_service()
    mock_grpc = _make_mock_grpc_client(available_qty=available_qty)

    with patch("borrow_service.services.borrow_service.get_settings", return_value=MOCK_SETTINGS):
        service = BorrowService(db=mock_db, lock_service=mock_lock, grpc_client=mock_grpc)
        record = await service.borrow_book(member_id, book_id)

    # Verify record fields
    assert str(record.book_id) == book_id
    assert str(record.member_id) == member_id
    assert record.status == BorrowStatus.ACTIVE
    assert record.fine_amount == Decimal("0.00")
    assert record.return_date is None

    # Verify due_date = borrow_date + 14 days
    expected_due = record.borrow_date + timedelta(days=14)
    assert record.due_date == expected_due

    # Verify lock was acquired and released
    mock_lock.acquire.assert_called_once()
    mock_lock.release.assert_called_once()


# ---------------------------------------------------------------------------
# Property 11: Duplicate Borrow Prevention
# ---------------------------------------------------------------------------
# Feature: library-management-system, Property 11: Duplicate Borrow Prevention


@pytest.mark.asyncio
@settings(max_examples=100)
@given(available_qty=available_qty_strategy)
async def test_property_11_duplicate_borrow_prevention(available_qty):
    """For any member who already has an active BorrowRecord for a given book,
    attempting to borrow the same book again is rejected with a 409 conflict.

    **Validates: Requirements 5.9**
    """
    member_id = str(uuid.uuid4())
    book_id = str(uuid.uuid4())

    # Mock DB to report a duplicate borrow exists
    mock_db = _make_mock_db_for_borrow(
        active_count=1, total_fines=Decimal("0.00"), has_duplicate=True
    )
    mock_lock = _make_mock_lock_service()
    mock_grpc = _make_mock_grpc_client(available_qty=available_qty)

    with patch("borrow_service.services.borrow_service.get_settings", return_value=MOCK_SETTINGS):
        service = BorrowService(db=mock_db, lock_service=mock_lock, grpc_client=mock_grpc)

        from fastapi import HTTPException

        with pytest.raises(HTTPException) as exc_info:
            await service.borrow_book(member_id, book_id)

        assert exc_info.value.status_code == 409
        assert "Duplicate borrow" in exc_info.value.detail

    # Lock should still be released
    mock_lock.release.assert_called_once()


# ---------------------------------------------------------------------------
# Property 12: Borrow Eligibility Enforcement
# ---------------------------------------------------------------------------
# Feature: library-management-system, Property 12: Borrow Eligibility Enforcement


@pytest.mark.asyncio
@settings(max_examples=100)
@given(
    active_count=st.integers(min_value=5, max_value=20),
    available_qty=available_qty_strategy,
)
async def test_property_12_borrow_eligibility_max_borrows(active_count, available_qty):
    """For any member at or above the maximum concurrent borrow limit,
    borrowing is rejected with 403.

    **Validates: Requirements 5.10**
    """
    member_id = str(uuid.uuid4())
    book_id = str(uuid.uuid4())

    mock_db = _make_mock_db_for_borrow(
        active_count=active_count, total_fines=Decimal("0.00")
    )
    mock_lock = _make_mock_lock_service()
    mock_grpc = _make_mock_grpc_client(available_qty=available_qty)

    with patch("borrow_service.services.borrow_service.get_settings", return_value=MOCK_SETTINGS):
        service = BorrowService(db=mock_db, lock_service=mock_lock, grpc_client=mock_grpc)

        from fastapi import HTTPException

        with pytest.raises(HTTPException) as exc_info:
            await service.borrow_book(member_id, book_id)

        assert exc_info.value.status_code == 403
        assert "limit" in exc_info.value.detail.lower()

    mock_lock.release.assert_called_once()


@pytest.mark.asyncio
@settings(max_examples=100)
@given(
    total_fines=st.decimals(
        min_value=Decimal("50.00"), max_value=Decimal("1000.00"), places=2
    ),
    available_qty=available_qty_strategy,
)
async def test_property_12_borrow_eligibility_fine_threshold(total_fines, available_qty):
    """For any member whose total outstanding fines meet or exceed the
    configured threshold, borrowing is rejected with 403.

    **Validates: Requirements 13.4**
    """
    member_id = str(uuid.uuid4())
    book_id = str(uuid.uuid4())

    # active_count below limit so we test the fine path
    mock_db = _make_mock_db_for_borrow(active_count=0, total_fines=total_fines)
    mock_lock = _make_mock_lock_service()
    mock_grpc = _make_mock_grpc_client(available_qty=available_qty)

    with patch("borrow_service.services.borrow_service.get_settings", return_value=MOCK_SETTINGS):
        service = BorrowService(db=mock_db, lock_service=mock_lock, grpc_client=mock_grpc)

        from fastapi import HTTPException

        with pytest.raises(HTTPException) as exc_info:
            await service.borrow_book(member_id, book_id)

        assert exc_info.value.status_code == 403
        assert "fines" in exc_info.value.detail.lower() or "threshold" in exc_info.value.detail.lower()

    mock_lock.release.assert_called_once()


# ---------------------------------------------------------------------------
# Property 13: Return Operation Correctness
# ---------------------------------------------------------------------------
# Feature: library-management-system, Property 13: Return Operation Correctness


@pytest.mark.asyncio
@settings(max_examples=100)
@given(data=st.data())
async def test_property_13_return_operation_correctness(data):
    """For any active BorrowRecord, returning it sets status to 'returned'
    and return_date to the current timestamp, leaving book_id, member_id,
    borrow_date, and due_date unchanged.

    **Validates: Requirements 6.1**
    """
    member_id = str(uuid.uuid4())
    book_id = str(uuid.uuid4())

    # Generate a borrow_date in the recent past (not overdue for simplicity)
    now = datetime.now(timezone.utc)
    borrow_date = now - timedelta(days=data.draw(st.integers(min_value=1, max_value=10)))
    due_date = borrow_date + timedelta(days=14)

    record = _make_borrow_record(
        member_id=member_id,
        book_id=book_id,
        borrow_date=borrow_date,
        due_date=due_date,
    )
    record_id = str(record.id)
    original_book_id = record.book_id
    original_member_id = record.member_id
    original_borrow_date = record.borrow_date
    original_due_date = record.due_date

    mock_db = _make_mock_db_for_return(record)
    mock_lock = _make_mock_lock_service()
    mock_grpc = _make_mock_grpc_client()

    with patch("borrow_service.services.borrow_service.get_settings", return_value=MOCK_SETTINGS):
        service = BorrowService(db=mock_db, lock_service=mock_lock, grpc_client=mock_grpc)
        returned_record = await service.return_book(record_id, member_id)

    # Verify status changed to returned
    assert returned_record.status == BorrowStatus.RETURNED
    # Verify return_date is set
    assert returned_record.return_date is not None
    # Verify other fields are unchanged
    assert returned_record.book_id == original_book_id
    assert returned_record.member_id == original_member_id
    assert returned_record.borrow_date == original_borrow_date
    assert returned_record.due_date == original_due_date


# ---------------------------------------------------------------------------
# Property 14: Fine Calculation
# ---------------------------------------------------------------------------
# Feature: library-management-system, Property 14: Fine Calculation


@pytest.mark.asyncio
@settings(max_examples=100)
@given(days_overdue=days_overdue_strategy)
async def test_property_14_fine_calculation(days_overdue):
    """For any BorrowRecord returned after its due date, the fine_amount
    equals min(fine_rate_per_day × days_overdue, 500.00) rounded to 2
    decimal places.

    **Validates: Requirements 6.3, 7.3, 7.4**
    """
    member_id = str(uuid.uuid4())
    book_id = str(uuid.uuid4())

    # Set up record so it's overdue by exactly `days_overdue` days
    now = datetime.now(timezone.utc)
    due_date = now - timedelta(days=days_overdue)
    borrow_date = due_date - timedelta(days=14)

    record = _make_borrow_record(
        member_id=member_id,
        book_id=book_id,
        borrow_date=borrow_date,
        due_date=due_date,
    )
    record_id = str(record.id)

    mock_db = _make_mock_db_for_return(record)
    mock_lock = _make_mock_lock_service()
    mock_grpc = _make_mock_grpc_client()

    with patch("borrow_service.services.borrow_service.get_settings", return_value=MOCK_SETTINGS):
        with patch("borrow_service.services.borrow_service.datetime") as mock_dt:
            # Ensure datetime.now returns a time that is `days_overdue` days after due_date
            mock_dt.now.return_value = now
            mock_dt.side_effect = lambda *a, **kw: datetime(*a, **kw)
            # Also allow timedelta to work normally
            service = BorrowService(db=mock_db, lock_service=mock_lock, grpc_client=mock_grpc)
            returned_record = await service.return_book(record_id, member_id)

    # Expected fine calculation
    rate = Decimal("1.00")
    max_fine = Decimal("500.00")
    expected_fine = min(rate * days_overdue, max_fine)
    expected_fine = Decimal(str(round(expected_fine, 2)))

    assert returned_record.fine_amount == expected_fine
    assert returned_record.status == BorrowStatus.RETURNED


# ---------------------------------------------------------------------------
# Property 15: Return Ownership Enforcement
# ---------------------------------------------------------------------------
# Feature: library-management-system, Property 15: Return Ownership Enforcement


@pytest.mark.asyncio
@settings(max_examples=100)
@given(data=st.data())
async def test_property_15_return_ownership_enforcement(data):
    """For any member attempting to return a BorrowRecord belonging to a
    different member, the operation is rejected with 403.

    **Validates: Requirements 6.6**
    """
    owner_id = str(uuid.uuid4())
    other_member_id = str(uuid.uuid4())
    book_id = str(uuid.uuid4())

    # Create a record owned by owner_id
    record = _make_borrow_record(member_id=owner_id, book_id=book_id)
    record_id = str(record.id)

    mock_db = _make_mock_db_for_return(record)
    mock_lock = _make_mock_lock_service()
    mock_grpc = _make_mock_grpc_client()

    with patch("borrow_service.services.borrow_service.get_settings", return_value=MOCK_SETTINGS):
        service = BorrowService(db=mock_db, lock_service=mock_lock, grpc_client=mock_grpc)

        from fastapi import HTTPException

        with pytest.raises(HTTPException) as exc_info:
            await service.return_book(record_id, other_member_id)

        assert exc_info.value.status_code == 403
        assert "Forbidden" in exc_info.value.detail or "forbidden" in exc_info.value.detail.lower()
