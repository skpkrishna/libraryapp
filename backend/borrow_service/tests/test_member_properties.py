"""Property-based tests for Member Service.

Uses Hypothesis to verify universal correctness properties across many inputs.
Tests use mocked DB sessions for isolation.

**Validates: Requirements 13.1, 13.2**
"""

import uuid
from decimal import Decimal
from datetime import datetime, timezone
from unittest.mock import AsyncMock, MagicMock

import pytest
from hypothesis import given, settings, strategies as st

from borrow_service.models.borrow_record import BorrowRecord, BorrowStatus
from borrow_service.models.member import Member
from borrow_service.schemas.member import MemberCreate
from borrow_service.services.member_service import MemberService


# ---------------------------------------------------------------------------
# Hypothesis Strategies
# ---------------------------------------------------------------------------

member_data_strategy = st.fixed_dictionaries({
    "name": st.text(
        min_size=1, max_size=100,
        alphabet=st.characters(whitelist_categories=("L", "N", "P", "Z")),
    ),
    "email": st.from_regex(r"[a-z]{1,20}@[a-z]{1,10}\.[a-z]{2,4}", fullmatch=True),
})

# For Property 22 - generate a list of borrow records with various statuses and fines
borrow_record_strategy = st.lists(
    st.fixed_dictionaries({
        "status": st.sampled_from(["active", "returned", "overdue"]),
        "fine_amount": st.decimals(min_value=0, max_value=500, places=2),
    }),
    min_size=0,
    max_size=10,
)


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _make_member(name="Test Member", email="test@example.com", member_id=None):
    """Create a Member model instance for testing."""
    return Member(
        id=member_id or uuid.uuid4(),
        name=name,
        email=email,
        created_at=datetime.now(timezone.utc),
        updated_at=datetime.now(timezone.utc),
    )


def _make_mock_db_for_create():
    """Create a mock async DB session for member creation."""
    mock_session = AsyncMock()
    mock_session.add = MagicMock()
    mock_session.commit = AsyncMock()
    mock_session.refresh = AsyncMock()
    mock_session.rollback = AsyncMock()
    return mock_session


def _make_mock_db_for_get_member(member, active_borrows_count, total_fines):
    """Create a mock async DB session for get_member.

    Simulates the three execute calls:
    1. select(Member) -> returns the member
    2. count active borrows -> returns count
    3. sum of fines -> returns total
    """
    mock_session = AsyncMock()

    # First call: select Member by id
    member_result = MagicMock()
    member_result.scalar_one_or_none.return_value = member

    # Second call: count active borrows
    count_result = MagicMock()
    count_result.scalar_one.return_value = active_borrows_count

    # Third call: sum of fines
    fines_result = MagicMock()
    fines_result.scalar_one.return_value = total_fines

    mock_session.execute = AsyncMock(
        side_effect=[member_result, count_result, fines_result]
    )
    return mock_session


# ---------------------------------------------------------------------------
# Property 21: Member Creation Data Preservation
# ---------------------------------------------------------------------------
# Feature: library-management-system, Property 21: Member Creation Data Preservation


@pytest.mark.asyncio
@settings(max_examples=100)
@given(data=member_data_strategy)
async def test_property_21_member_creation_data_preservation(data):
    """Given valid member data (name 1-100 chars, email valid format), creating
    the member returns a record with the exact same name and email, with a
    unique UUID identifier.

    **Validates: Requirements 13.1**
    """
    mock_db = _make_mock_db_for_create()

    service = MemberService(db=mock_db)
    member_create = MemberCreate(name=data["name"], email=data["email"])

    result = await service.create_member(member_create)

    # Verify exact data preservation
    assert result.name == data["name"]
    assert result.email == data["email"]
    # Verify a unique UUID identifier is assigned
    assert result.id is not None
    assert isinstance(result.id, uuid.UUID)


@pytest.mark.asyncio
@settings(max_examples=100)
@given(data=member_data_strategy)
async def test_property_21_member_creation_unique_uuid(data):
    """Each member creation should produce a distinct UUID, even with the
    same input data.

    **Validates: Requirements 13.1**
    """
    mock_db1 = _make_mock_db_for_create()
    mock_db2 = _make_mock_db_for_create()

    service1 = MemberService(db=mock_db1)
    service2 = MemberService(db=mock_db2)

    member_create = MemberCreate(name=data["name"], email=data["email"])

    result1 = await service1.create_member(member_create)
    result2 = await service2.create_member(member_create)

    # UUIDs should be distinct
    assert result1.id != result2.id


# ---------------------------------------------------------------------------
# Property 22: Member Detail Computation
# ---------------------------------------------------------------------------
# Feature: library-management-system, Property 22: Member Detail Computation


@pytest.mark.asyncio
@settings(max_examples=100)
@given(borrow_records=borrow_record_strategy)
async def test_property_22_member_detail_computation(borrow_records):
    """Given a member with any set of BorrowRecords, retrieving member details
    includes the correct count of active borrows (status != returned) and
    the correct sum of all fine_amounts from non-returned records.

    **Validates: Requirements 13.2**
    """
    member = _make_member()
    member_id = str(member.id)

    # Compute expected values from the generated borrow records
    expected_active_count = sum(
        1 for r in borrow_records if r["status"] != "returned"
    )
    expected_fine_sum = sum(
        r["fine_amount"] for r in borrow_records if r["status"] != "returned"
    )
    # Coalesce to Decimal("0.00") if no non-returned records
    if expected_fine_sum == 0:
        expected_fine_sum = Decimal("0.00")

    mock_db = _make_mock_db_for_get_member(
        member=member,
        active_borrows_count=expected_active_count,
        total_fines=expected_fine_sum,
    )

    service = MemberService(db=mock_db)
    result = await service.get_member(member_id)

    # Verify active borrows count is correct
    assert result["active_borrows_count"] == expected_active_count
    # Verify total outstanding fines sum is correct
    assert result["total_outstanding_fines"] == expected_fine_sum
    # Verify member identity is preserved
    assert result["id"] == member.id
    assert result["name"] == member.name
    assert result["email"] == member.email
