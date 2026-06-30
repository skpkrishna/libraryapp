"""Property-based tests for Book Service.

Uses Hypothesis to verify universal correctness properties across many inputs.
Tests use mocked DB sessions and Redis for isolation.

**Validates: Requirements 4.1, 4.3, 4.4, 8.4, 8.5, 9.3**
"""

import uuid
from contextlib import asynccontextmanager
from datetime import datetime, timezone
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from hypothesis import given, settings, strategies as st

from book_service.grpc_server import book_pb2
from book_service.grpc_server.book_service_impl import BookAvailabilityServiceImpl
from book_service.models.book import Book
from book_service.schemas.book import BookCreate, BookUpdate
from book_service.services.book_service import BookService
from book_service.services.cache_service import CacheService


# ---------------------------------------------------------------------------
# Hypothesis Strategies
# ---------------------------------------------------------------------------

book_data_strategy = st.fixed_dictionaries({
    "title": st.text(
        min_size=1, max_size=500,
        alphabet=st.characters(whitelist_categories=("L", "N", "P", "Z")),
    ),
    "author": st.text(
        min_size=1, max_size=200,
        alphabet=st.characters(whitelist_categories=("L", "N", "P", "Z")),
    ),
    "isbn": st.text(
        min_size=13, max_size=13,
        alphabet=st.characters(whitelist_categories=("Nd",)),
    ),
    "total_quantity": st.integers(min_value=1, max_value=10000),
})

# Strategy for pagination parameters
pagination_strategy = st.fixed_dictionaries({
    "n_books": st.integers(min_value=0, max_value=50),
    "page": st.integers(min_value=1, max_value=10),
    "page_size": st.integers(min_value=1, max_value=100),
})

# Strategy for partial update fields (at least one field set)
update_fields_strategy = st.fixed_dictionaries({
    "title": st.one_of(st.none(), st.text(
        min_size=1, max_size=500,
        alphabet=st.characters(whitelist_categories=("L", "N", "P", "Z")),
    )),
    "author": st.one_of(st.none(), st.text(
        min_size=1, max_size=200,
        alphabet=st.characters(whitelist_categories=("L", "N", "P", "Z")),
    )),
    "isbn": st.one_of(st.none(), st.text(
        min_size=13, max_size=13,
        alphabet=st.characters(whitelist_categories=("Nd",)),
    )),
    "total_quantity": st.one_of(st.none(), st.integers(min_value=1, max_value=10000)),
}).filter(lambda d: any(v is not None for v in d.values()))

# Strategy for quantity testing
quantity_strategy = st.fixed_dictionaries({
    "total_quantity": st.integers(min_value=1, max_value=10000),
    "available_quantity": st.integers(min_value=1, max_value=10000),
}).filter(lambda d: d["available_quantity"] <= d["total_quantity"])


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _make_book(
    title="Test Book",
    author="Test Author",
    isbn="1234567890123",
    total_quantity=10,
    available_quantity=10,
    book_id=None,
):
    """Create a Book model instance for testing."""
    return Book(
        id=book_id or uuid.uuid4(),
        title=title,
        author=author,
        isbn=isbn,
        total_quantity=total_quantity,
        available_quantity=available_quantity,
        created_at=datetime.now(timezone.utc),
        updated_at=datetime.now(timezone.utc),
    )


def _make_mock_db_session(book=None, books_list=None, total_count=None):
    """Create a mock async DB session.

    If book is provided, scalar_one_or_none returns that book.
    If books_list is provided, scalars().all() returns that list.
    """
    mock_session = AsyncMock()

    if books_list is not None:
        # For list_books, we need two execute calls:
        # 1st for count, 2nd for items
        count_result = MagicMock()
        count_result.scalar_one.return_value = total_count if total_count is not None else len(books_list)

        items_result = MagicMock()
        scalars_mock = MagicMock()
        scalars_mock.all.return_value = books_list
        items_result.scalars.return_value = scalars_mock

        mock_session.execute = AsyncMock(side_effect=[count_result, items_result])
    elif book is not None:
        result = MagicMock()
        result.scalar_one_or_none.return_value = book
        mock_session.execute = AsyncMock(return_value=result)

    mock_session.commit = AsyncMock()
    mock_session.refresh = AsyncMock()
    mock_session.add = MagicMock()
    mock_session.delete = AsyncMock()
    mock_session.rollback = AsyncMock()

    return mock_session


def _make_mock_cache():
    """Create a mock CacheService."""
    cache = AsyncMock(spec=CacheService)
    cache.get_book = AsyncMock(return_value=None)
    cache.set_book = AsyncMock()
    cache.invalidate_book = AsyncMock()
    return cache


def _make_session_factory(book=None):
    """Create a mock async session factory for gRPC tests."""
    mock_session = AsyncMock()
    mock_result = MagicMock()
    mock_result.scalar_one_or_none.return_value = book
    mock_session.execute = AsyncMock(return_value=mock_result)
    mock_session.commit = AsyncMock()
    mock_session.refresh = AsyncMock()
    mock_session.add = MagicMock()

    @asynccontextmanager
    async def session_factory():
        yield mock_session

    return session_factory, mock_session


# ---------------------------------------------------------------------------
# Property 7: Book Creation Data Preservation
# ---------------------------------------------------------------------------
# Feature: library-management-system, Property 7: Book Creation Data Preservation


@pytest.mark.asyncio
@settings(max_examples=100)
@given(data=book_data_strategy)
async def test_property_7_book_creation_data_preservation(data):
    """Given valid book creation data, after create_book, the returned book
    has exact same title/author/isbn/total_quantity and
    available_quantity == total_quantity.

    **Validates: Requirements 4.1**
    """
    mock_db = _make_mock_db_session()
    mock_cache = _make_mock_cache()

    # Make refresh populate the book with the data it was created with
    async def mock_refresh(obj):
        # The book object should already have the fields set
        pass

    mock_db.refresh = mock_refresh

    service = BookService(db=mock_db, cache=mock_cache)
    book_create = BookCreate(**data)

    result = await service.create_book(book_create)

    # Verify exact data preservation
    assert result.title == data["title"]
    assert result.author == data["author"]
    assert result.isbn == data["isbn"]
    assert result.total_quantity == data["total_quantity"]
    # available_quantity must equal total_quantity on creation
    assert result.available_quantity == data["total_quantity"]


# ---------------------------------------------------------------------------
# Property 8: Pagination Correctness
# ---------------------------------------------------------------------------
# Feature: library-management-system, Property 8: Pagination Correctness


@pytest.mark.asyncio
@settings(max_examples=100)
@given(params=pagination_strategy)
async def test_property_8_pagination_correctness(params):
    """Given N books and any valid page/page_size, list_books returns at most
    page_size items and total_count == N.

    **Validates: Requirements 4.3**
    """
    n_books = params["n_books"]
    page = params["page"]
    page_size = params["page_size"]

    # Generate N books
    all_books = [
        _make_book(title=f"Book {i}", isbn=f"{i:013d}")
        for i in range(n_books)
    ]

    # Clamp page_size as the service does
    effective_page_size = min(max(page_size, 1), 100)
    effective_page = max(page, 1)
    offset = (effective_page - 1) * effective_page_size

    # Calculate expected slice
    expected_items = all_books[offset: offset + effective_page_size]

    mock_db = _make_mock_db_session(
        books_list=expected_items,
        total_count=n_books,
    )
    mock_cache = _make_mock_cache()

    service = BookService(db=mock_db, cache=mock_cache)
    items, total_count = await service.list_books(page=page, page_size=page_size)

    # Verify total_count equals N
    assert total_count == n_books
    # Verify at most page_size items returned
    assert len(items) <= effective_page_size
    # Verify items is the correct contiguous slice
    assert items == expected_items


# ---------------------------------------------------------------------------
# Property 9: Partial Update Field Isolation
# ---------------------------------------------------------------------------
# Feature: library-management-system, Property 9: Partial Update Field Isolation


@pytest.mark.asyncio
@settings(max_examples=100)
@given(update_data=update_fields_strategy)
async def test_property_9_partial_update_field_isolation(update_data):
    """Given a book and a partial update with some fields, only those fields
    change. Other fields retain their pre-update values.

    **Validates: Requirements 4.4**
    """
    # Create original book with known values
    original_book = _make_book(
        title="Original Title",
        author="Original Author",
        isbn="9780000000001",
        total_quantity=50,
        available_quantity=50,
    )
    original_title = original_book.title
    original_author = original_book.author
    original_isbn = original_book.isbn
    original_total_quantity = original_book.total_quantity
    original_available_quantity = original_book.available_quantity

    mock_db = _make_mock_db_session(book=original_book)
    mock_cache = _make_mock_cache()

    # Make refresh a no-op (book already mutated in-place)
    mock_db.refresh = AsyncMock()

    service = BookService(db=mock_db, cache=mock_cache)

    # Build the update schema with only non-None fields marked as set
    update_kwargs = {k: v for k, v in update_data.items() if v is not None}
    book_update = BookUpdate(**update_kwargs)

    result = await service.update_book(str(original_book.id), book_update)

    # Check: fields that were set in the update should have new values
    # Fields that were NOT set should retain original values
    if "title" in update_kwargs:
        assert result.title == update_kwargs["title"]
    else:
        assert result.title == original_title

    if "author" in update_kwargs:
        assert result.author == update_kwargs["author"]
    else:
        assert result.author == original_author

    if "isbn" in update_kwargs:
        assert result.isbn == update_kwargs["isbn"]
    else:
        assert result.isbn == original_isbn

    if "total_quantity" in update_kwargs:
        assert result.total_quantity == update_kwargs["total_quantity"]
    else:
        assert result.total_quantity == original_total_quantity

    # available_quantity should not change unless total_quantity dropped below it
    if "total_quantity" not in update_kwargs:
        assert result.available_quantity == original_available_quantity


# ---------------------------------------------------------------------------
# Property 17: Quantity Adjustment Correctness
# ---------------------------------------------------------------------------
# Feature: library-management-system, Property 17: Quantity Adjustment Correctness


@pytest.mark.asyncio
@settings(max_examples=100)
@given(data=quantity_strategy)
async def test_property_17_decrement_quantity_correctness(data):
    """Given a book with available_quantity Q > 0, DecrementQuantity returns Q-1.

    **Validates: Requirements 8.4**
    """
    total_quantity = data["total_quantity"]
    available_quantity = data["available_quantity"]

    book = _make_book(
        total_quantity=total_quantity,
        available_quantity=available_quantity,
    )
    session_factory, mock_session = _make_session_factory(book)
    service = BookAvailabilityServiceImpl(session_factory)

    request = book_pb2.BookRequest(book_id=str(book.id))
    response = await service.DecrementQuantity(request, None)

    assert response.success is True
    assert response.updated_quantity == available_quantity - 1


@pytest.mark.asyncio
@settings(max_examples=100)
@given(data=st.fixed_dictionaries({
    "total_quantity": st.integers(min_value=1, max_value=10000),
    "available_quantity": st.integers(min_value=0, max_value=9999),
}).filter(lambda d: d["available_quantity"] < d["total_quantity"]))
async def test_property_17_increment_quantity_correctness(data):
    """Given a book with available_quantity Q < total_quantity,
    IncrementQuantity returns Q+1.

    **Validates: Requirements 8.5**
    """
    total_quantity = data["total_quantity"]
    available_quantity = data["available_quantity"]

    book = _make_book(
        total_quantity=total_quantity,
        available_quantity=available_quantity,
    )
    session_factory, mock_session = _make_session_factory(book)
    service = BookAvailabilityServiceImpl(session_factory)

    request = book_pb2.BookRequest(book_id=str(book.id))
    response = await service.IncrementQuantity(request, None)

    assert response.success is True
    assert response.updated_quantity == available_quantity + 1


@pytest.mark.asyncio
@settings(max_examples=100)
@given(total_quantity=st.integers(min_value=1, max_value=10000))
async def test_property_17_increment_bounded_by_total(total_quantity):
    """Given a book with available_quantity == total_quantity,
    IncrementQuantity does not exceed total_quantity.

    **Validates: Requirements 8.5**
    """
    book = _make_book(
        total_quantity=total_quantity,
        available_quantity=total_quantity,
    )
    session_factory, mock_session = _make_session_factory(book)
    service = BookAvailabilityServiceImpl(session_factory)

    request = book_pb2.BookRequest(book_id=str(book.id))
    response = await service.IncrementQuantity(request, None)

    assert response.success is True
    assert response.updated_quantity == total_quantity


# ---------------------------------------------------------------------------
# Property 18: Cache Invalidation on Mutation
# ---------------------------------------------------------------------------
# Feature: library-management-system, Property 18: Cache Invalidation on Mutation


@pytest.mark.asyncio
@settings(max_examples=100)
@given(data=book_data_strategy)
async def test_property_18_cache_invalidation_on_create(data):
    """After create_book, the cache for that book should not contain stale data.
    Since creation populates a new key, we verify no pre-existing cache is
    left that could conflict. The service doesn't cache on create, so we just
    verify the operation completes without polluting cache.

    Note: The current implementation doesn't explicitly invalidate on create
    since the book didn't exist before. This test verifies the cache service
    is not called with stale data.

    **Validates: Requirements 9.3**
    """
    mock_db = _make_mock_db_session()
    mock_cache = _make_mock_cache()
    mock_db.refresh = AsyncMock()

    service = BookService(db=mock_db, cache=mock_cache)
    book_create = BookCreate(**data)

    await service.create_book(book_create)

    # On creation, set_book should NOT be called (cache is populated on read miss)
    mock_cache.set_book.assert_not_called()


@pytest.mark.asyncio
@settings(max_examples=100)
@given(update_data=update_fields_strategy)
async def test_property_18_cache_invalidation_on_update(update_data):
    """After update_book, the cache key for that book should be invalidated
    (deleted).

    **Validates: Requirements 9.3**
    """
    original_book = _make_book()
    book_id = str(original_book.id)

    mock_db = _make_mock_db_session(book=original_book)
    mock_cache = _make_mock_cache()
    mock_db.refresh = AsyncMock()

    service = BookService(db=mock_db, cache=mock_cache)

    update_kwargs = {k: v for k, v in update_data.items() if v is not None}
    book_update = BookUpdate(**update_kwargs)

    await service.update_book(book_id, book_update)

    # Verify cache invalidation was called
    mock_cache.invalidate_book.assert_called_once_with(book_id)


@pytest.mark.asyncio
@settings(max_examples=100)
@given(total_quantity=st.integers(min_value=1, max_value=10000))
async def test_property_18_cache_invalidation_on_delete(total_quantity):
    """After delete_book, the cache key for that book should be invalidated
    (deleted).

    **Validates: Requirements 9.3**
    """
    # Book with available == total means no outstanding borrows (can delete)
    book = _make_book(
        total_quantity=total_quantity,
        available_quantity=total_quantity,
    )
    book_id = str(book.id)

    mock_db = _make_mock_db_session(book=book)
    mock_cache = _make_mock_cache()

    service = BookService(db=mock_db, cache=mock_cache)

    await service.delete_book(book_id)

    # Verify cache invalidation was called
    mock_cache.invalidate_book.assert_called_once_with(book_id)
