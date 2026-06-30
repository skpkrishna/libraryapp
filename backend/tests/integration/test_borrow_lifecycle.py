"""End-to-end tests for the borrow/return lifecycle.

Validates the complete borrow and return flow through the BorrowService
with mocked external dependencies (gRPC client, Redis lock service, database).

Requirements: 5.1, 5.2, 6.1, 6.2
"""

import uuid
from datetime import datetime, timedelta, timezone
from decimal import Decimal
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
import pytest_asyncio

from borrow_service.models.borrow_record import BorrowRecord, BorrowStatus
from borrow_service.services.borrow_service import BorrowService


# ── Helpers ──────────────────────────────────────────────────────────────────


def _make_mock_db_session():
    """Create a mock async DB session with common operations."""
    session = AsyncMock()
    session.add = MagicMock()
    session.commit = AsyncMock()
    session.refresh = AsyncMock()
    return session


def _make_mock_lock_service(acquire_returns="lock-id-123", release_returns=True):
    """Create a mock lock service.

    Args:
        acquire_returns: Value returned by acquire. Use None to simulate timeout.
        release_returns: Value returned by release.
    """
    lock_service = AsyncMock()
    lock_service.acquire = AsyncMock(return_value=acquire_returns)
    lock_service.release = AsyncMock(return_value=release_returns)
    return lock_service


def _make_mock_grpc_client(available_qty=5, found=True, decrement_success=True, increment_success=True):
    """Create a mock gRPC client for Book Service communication.

    Args:
        available_qty: Available quantity returned by check_availability.
        found: Whether the book is found.
        decrement_success: Whether decrement_quantity succeeds.
        increment_success: Whether increment_quantity succeeds.
    """
    grpc_client = AsyncMock()
    grpc_client.check_availability = AsyncMock(return_value=(available_qty, found))
    grpc_client.decrement_quantity = AsyncMock(
        return_value=(available_qty - 1, decrement_success, "")
    )
    grpc_client.increment_quantity = AsyncMock(
        return_value=(available_qty + 1, increment_success, "")
    )
    return grpc_client


def _make_borrow_record(
    member_id, book_id, borrow_date=None, due_date=None, status=BorrowStatus.ACTIVE
):
    """Create a BorrowRecord instance for testing."""
    now = borrow_date or datetime.now(timezone.utc)
    record = BorrowRecord(
        id=uuid.uuid4(),
        book_id=uuid.UUID(book_id) if isinstance(book_id, str) else book_id,
        member_id=uuid.UUID(member_id) if isinstance(member_id, str) else member_id,
        borrow_date=now,
        due_date=due_date or (now + timedelta(days=14)),
        return_date=None,
        fine_amount=Decimal("0.00"),
        status=status,
    )
    return record


# ── Test: Complete Borrow Flow ───────────────────────────────────────────────


@pytest.mark.asyncio
@patch("borrow_service.services.borrow_service.get_settings")
async def test_complete_borrow_flow(mock_get_settings):
    """Test complete borrow flow: lock acquired → availability checked →
    quantity decremented → record created with correct due_date → lock released.

    Validates: Requirements 5.1, 5.2
    """
    # Setup settings mock
    settings = MagicMock()
    settings.max_concurrent_borrows = 5
    settings.fine_blocking_threshold = Decimal("50.00")
    settings.borrow_duration_days = 14
    settings.fine_rate_per_day = Decimal("1.00")
    settings.max_fine_per_record = Decimal("500.00")
    mock_get_settings.return_value = settings

    member_id = str(uuid.uuid4())
    book_id = str(uuid.uuid4())

    # Create mocks
    db_session = _make_mock_db_session()
    lock_service = _make_mock_lock_service()
    grpc_client = _make_mock_grpc_client(available_qty=5, found=True)

    # Mock DB queries for eligibility checks (no active borrows, no fines)
    count_result = MagicMock()
    count_result.scalar_one.return_value = 0
    fine_result = MagicMock()
    fine_result.scalar_one.return_value = Decimal("0.00")
    duplicate_result = MagicMock()
    duplicate_result.scalar_one.return_value = 0

    db_session.execute = AsyncMock(
        side_effect=[count_result, fine_result, duplicate_result]
    )

    # Make refresh populate the record's fields
    async def refresh_side_effect(record):
        pass  # Record already has the fields set

    db_session.refresh = AsyncMock(side_effect=refresh_side_effect)

    # Execute
    service = BorrowService(db_session, lock_service, grpc_client)
    record = await service.borrow_book(member_id, book_id)

    # Verify lock was acquired and released
    lock_service.acquire.assert_called_once_with(f"book:{book_id}")
    lock_service.release.assert_called_once_with(f"book:{book_id}", "lock-id-123")

    # Verify gRPC calls
    grpc_client.check_availability.assert_called_once_with(book_id)
    grpc_client.decrement_quantity.assert_called_once_with(book_id)

    # Verify record has correct fields
    assert record.book_id == uuid.UUID(book_id)
    assert record.member_id == uuid.UUID(member_id)
    assert record.status == BorrowStatus.ACTIVE
    assert record.fine_amount == Decimal("0.00")
    assert record.return_date is None

    # Verify due_date is borrow_date + 14 days
    expected_due = record.borrow_date + timedelta(days=14)
    assert record.due_date == expected_due

    # Verify DB was committed
    db_session.add.assert_called_once()
    db_session.commit.assert_called_once()


# ── Test: Complete Return Flow ───────────────────────────────────────────────


@pytest.mark.asyncio
@patch("borrow_service.services.borrow_service.get_settings")
async def test_complete_return_flow(mock_get_settings):
    """Test complete return flow: record found → status set to returned →
    return_date set → quantity incremented via gRPC.

    Validates: Requirements 6.1, 6.2
    """
    settings = MagicMock()
    settings.fine_rate_per_day = Decimal("1.00")
    settings.max_fine_per_record = Decimal("500.00")
    mock_get_settings.return_value = settings

    member_id = str(uuid.uuid4())
    book_id = str(uuid.uuid4())
    borrow_date = datetime.now(timezone.utc) - timedelta(days=7)

    # Create an active borrow record (not overdue)
    record = _make_borrow_record(
        member_id=member_id,
        book_id=book_id,
        borrow_date=borrow_date,
        due_date=borrow_date + timedelta(days=14),
    )
    borrow_record_id = str(record.id)

    # Create mocks
    db_session = _make_mock_db_session()
    lock_service = _make_mock_lock_service()
    grpc_client = _make_mock_grpc_client()

    # Mock DB query to return the borrow record
    query_result = MagicMock()
    query_result.scalar_one_or_none.return_value = record
    db_session.execute = AsyncMock(return_value=query_result)

    # Execute
    service = BorrowService(db_session, lock_service, grpc_client)
    returned_record = await service.return_book(borrow_record_id, member_id)

    # Verify record status changed to returned
    assert returned_record.status == BorrowStatus.RETURNED
    assert returned_record.return_date is not None

    # Verify gRPC increment was called
    grpc_client.increment_quantity.assert_called_once_with(book_id)

    # Verify no fine (returned within due date)
    assert returned_record.fine_amount == Decimal("0.00")

    # Verify DB was committed
    db_session.commit.assert_called_once()


# ── Test: Overdue Return with Fine ───────────────────────────────────────────


@pytest.mark.asyncio
@patch("borrow_service.services.borrow_service.get_settings")
async def test_overdue_return_calculates_fine(mock_get_settings):
    """Test that returning an overdue book calculates fine correctly.

    Fine = fine_rate_per_day × days_overdue, capped at max_fine_per_record.

    Validates: Requirements 6.1, 6.2 (fine calculation aspect)
    """
    settings = MagicMock()
    settings.fine_rate_per_day = Decimal("1.00")
    settings.max_fine_per_record = Decimal("500.00")
    mock_get_settings.return_value = settings

    member_id = str(uuid.uuid4())
    book_id = str(uuid.uuid4())

    # Create a record that is 5 days overdue
    borrow_date = datetime.now(timezone.utc) - timedelta(days=19)
    due_date = borrow_date + timedelta(days=14)  # 5 days ago

    record = _make_borrow_record(
        member_id=member_id,
        book_id=book_id,
        borrow_date=borrow_date,
        due_date=due_date,
        status=BorrowStatus.OVERDUE,
    )
    borrow_record_id = str(record.id)

    # Create mocks
    db_session = _make_mock_db_session()
    lock_service = _make_mock_lock_service()
    grpc_client = _make_mock_grpc_client()

    # Mock DB query to return the borrow record
    query_result = MagicMock()
    query_result.scalar_one_or_none.return_value = record
    db_session.execute = AsyncMock(return_value=query_result)

    # Execute
    service = BorrowService(db_session, lock_service, grpc_client)
    returned_record = await service.return_book(borrow_record_id, member_id)

    # Verify returned
    assert returned_record.status == BorrowStatus.RETURNED
    assert returned_record.return_date is not None

    # Verify fine was calculated (rate=1.00 × 5 days = 5.00)
    # Allow slight variation since "now" is calculated at runtime
    assert returned_record.fine_amount >= Decimal("5.00")
    assert returned_record.fine_amount <= Decimal("500.00")

    # Verify gRPC increment was called
    grpc_client.increment_quantity.assert_called_once_with(book_id)


# ── Test: Concurrent Borrow Prevention (Lock Timeout) ────────────────────────


@pytest.mark.asyncio
@patch("borrow_service.services.borrow_service.get_settings")
async def test_concurrent_borrow_prevention_lock_timeout(mock_get_settings):
    """Test that a 503 error is returned when the distributed lock cannot be acquired.

    Validates: Requirements 5.1 (lock acquisition), 5.6 (timeout → 503)
    """
    settings = MagicMock()
    settings.max_concurrent_borrows = 5
    settings.fine_blocking_threshold = Decimal("50.00")
    settings.borrow_duration_days = 14
    mock_get_settings.return_value = settings

    member_id = str(uuid.uuid4())
    book_id = str(uuid.uuid4())

    # Create mocks - lock acquisition fails (returns None)
    db_session = _make_mock_db_session()
    lock_service = _make_mock_lock_service(acquire_returns=None)
    grpc_client = _make_mock_grpc_client()

    # Execute
    service = BorrowService(db_session, lock_service, grpc_client)

    from fastapi import HTTPException

    with pytest.raises(HTTPException) as exc_info:
        await service.borrow_book(member_id, book_id)

    # Verify 503 status code
    assert exc_info.value.status_code == 503
    assert "busy" in exc_info.value.detail.lower()

    # Verify lock was attempted but never released (since it was never acquired)
    lock_service.acquire.assert_called_once_with(f"book:{book_id}")
    lock_service.release.assert_not_called()

    # Verify gRPC was never called (lock was not acquired)
    grpc_client.check_availability.assert_not_called()
    grpc_client.decrement_quantity.assert_not_called()


# ── Test: Full Lifecycle (Borrow → Return) ───────────────────────────────────


@pytest.mark.asyncio
@patch("borrow_service.services.borrow_service.get_settings")
async def test_full_borrow_return_lifecycle(mock_get_settings):
    """Test the full lifecycle: borrow a book → verify record → return it → verify record.

    Validates: Requirements 5.1, 5.2, 6.1, 6.2
    """
    settings = MagicMock()
    settings.max_concurrent_borrows = 5
    settings.fine_blocking_threshold = Decimal("50.00")
    settings.borrow_duration_days = 14
    settings.fine_rate_per_day = Decimal("1.00")
    settings.max_fine_per_record = Decimal("500.00")
    mock_get_settings.return_value = settings

    member_id = str(uuid.uuid4())
    book_id = str(uuid.uuid4())

    # Create mocks
    db_session = _make_mock_db_session()
    lock_service = _make_mock_lock_service()
    grpc_client = _make_mock_grpc_client(available_qty=5, found=True)

    # ── Phase 1: Borrow ──────────────────────────────────────────────────

    # Mock DB queries for eligibility (no active borrows, no fines, no duplicates)
    count_result = MagicMock()
    count_result.scalar_one.return_value = 0
    fine_result = MagicMock()
    fine_result.scalar_one.return_value = Decimal("0.00")
    duplicate_result = MagicMock()
    duplicate_result.scalar_one.return_value = 0

    db_session.execute = AsyncMock(
        side_effect=[count_result, fine_result, duplicate_result]
    )

    service = BorrowService(db_session, lock_service, grpc_client)
    borrow_record = await service.borrow_book(member_id, book_id)

    # Verify borrow record
    assert borrow_record.status == BorrowStatus.ACTIVE
    assert borrow_record.book_id == uuid.UUID(book_id)
    assert borrow_record.member_id == uuid.UUID(member_id)
    assert borrow_record.due_date == borrow_record.borrow_date + timedelta(days=14)
    assert borrow_record.fine_amount == Decimal("0.00")
    assert borrow_record.return_date is None

    # Verify gRPC decrement was called
    grpc_client.decrement_quantity.assert_called_once_with(book_id)

    # ── Phase 2: Return ──────────────────────────────────────────────────

    borrow_record_id = str(borrow_record.id)

    # Reset mocks for return phase
    db_session.reset_mock()
    grpc_client.reset_mock()
    lock_service.reset_mock()

    # Mock DB query to return the borrow record for return_book
    query_result = MagicMock()
    query_result.scalar_one_or_none.return_value = borrow_record
    db_session.execute = AsyncMock(return_value=query_result)
    db_session.commit = AsyncMock()
    db_session.refresh = AsyncMock()

    # Re-setup gRPC mock for increment
    grpc_client.increment_quantity = AsyncMock(return_value=(6, True, ""))

    returned_record = await service.return_book(borrow_record_id, member_id)

    # Verify return record
    assert returned_record.status == BorrowStatus.RETURNED
    assert returned_record.return_date is not None
    assert returned_record.fine_amount == Decimal("0.00")  # Not overdue

    # Verify gRPC increment was called (quantity restored)
    grpc_client.increment_quantity.assert_called_once_with(book_id)

    # Verify DB was committed
    db_session.commit.assert_called_once()
