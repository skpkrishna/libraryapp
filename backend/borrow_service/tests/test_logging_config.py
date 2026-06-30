"""Unit tests for borrow_service logging configuration."""

import json
import logging
import sys
from io import StringIO

import pytest

from borrow_service.correlation import request_id_ctx
from borrow_service.logging_config import setup_logging


@pytest.fixture(autouse=True)
def _reset_root_logger():
    """Reset root logger after each test to avoid side effects."""
    yield
    root = logging.getLogger()
    root.handlers.clear()
    root.setLevel(logging.WARNING)


def test_setup_logging_produces_json_output():
    """Verify that setup_logging configures JSON output to stdout."""
    setup_logging("borrow_service", "INFO")

    # Capture output
    stream = StringIO()
    root = logging.getLogger()
    root.handlers[0].stream = stream

    logging.info("test message")

    output = stream.getvalue().strip()
    parsed = json.loads(output)

    assert parsed["level"] == "INFO"
    assert parsed["service_name"] == "borrow_service"
    assert parsed["message"] == "test message"
    assert "timestamp" in parsed
    assert "module" in parsed
    assert "request_id" in parsed


def test_setup_logging_includes_request_id_from_context():
    """Verify that request_id from contextvars appears in log output."""
    setup_logging("borrow_service", "INFO")

    stream = StringIO()
    root = logging.getLogger()
    root.handlers[0].stream = stream

    token = request_id_ctx.set("test-request-123")
    try:
        logging.info("correlated message")
    finally:
        request_id_ctx.reset(token)

    output = stream.getvalue().strip()
    parsed = json.loads(output)

    assert parsed["request_id"] == "test-request-123"


def test_setup_logging_respects_log_level():
    """Verify that log level filtering works correctly."""
    setup_logging("borrow_service", "WARNING")

    stream = StringIO()
    root = logging.getLogger()
    root.handlers[0].stream = stream

    logging.info("should be suppressed")
    logging.warning("should appear")

    output = stream.getvalue().strip()
    # Only one line (the warning)
    lines = [l for l in output.split("\n") if l.strip()]
    assert len(lines) == 1

    parsed = json.loads(lines[0])
    assert parsed["level"] == "WARNING"
    assert parsed["message"] == "should appear"


def test_setup_logging_defaults_to_info():
    """Verify that default log level is INFO when not specified."""
    setup_logging("borrow_service")

    stream = StringIO()
    root = logging.getLogger()
    root.handlers[0].stream = stream

    logging.debug("should be suppressed")
    logging.info("should appear")

    output = stream.getvalue().strip()
    lines = [l for l in output.split("\n") if l.strip()]
    assert len(lines) == 1

    parsed = json.loads(lines[0])
    assert parsed["level"] == "INFO"


def test_log_output_is_single_line():
    """Verify that even messages with newlines produce single-line JSON."""
    setup_logging("borrow_service", "INFO")

    stream = StringIO()
    root = logging.getLogger()
    root.handlers[0].stream = stream

    logging.info("line1\nline2\nline3")

    output = stream.getvalue()
    # Should be exactly one line (plus trailing newline)
    lines = [l for l in output.split("\n") if l.strip()]
    assert len(lines) == 1

    parsed = json.loads(lines[0])
    assert "line1\nline2\nline3" in parsed["message"]


def test_config_has_log_level_field():
    """Verify that the Settings class has a log_level field with default INFO."""
    from borrow_service.config import Settings

    settings = Settings(
        database_url="postgresql+asyncpg://user:pass@localhost:5432/test_db"
    )
    assert settings.log_level == "INFO"
