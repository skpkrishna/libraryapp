"""Borrow Service database package."""

from borrow_service.db.session import get_db_session

__all__ = ["get_db_session"]
