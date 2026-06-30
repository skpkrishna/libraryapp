"""Unit tests for structured JSON logging configuration."""

import json
import logging

import pytest

from book_service.correlation import request_id_ctx
from book_service.logging_config import setup_logging


@pytest.fixture(autouse=True)
def reset_root_logger():
    """Reset the root logger after each test."""
    yield
    root = logging.getLogger()
    root.handlers.clear()
    root.setLevel(logging.WARNING)


class TestSetupLogging:
    """Tests for setup_logging function."""

    def test_configures_root_logger_with_json_handler(self):
        setup_logging("book_service", "INFO")
        root = logging.getLogger()
        assert len(root.handlers) == 1
        assert root.level == logging.INFO

    def test_json_output_contains_required_fields(self, capsys):
        setup_logging("book_service", "INFO")
        logger = logging.getLogger("test_module")
        logger.info("Test message")

        captured = capsys.readouterr()
        log_entry = json.loads(captured.out.strip())

        assert "timestamp" in log_entry
        assert log_entry["level"] == "INFO"
        assert log_entry["service_name"] == "book_service"
        assert log_entry["message"] == "Test message"
        assert "module" in log_entry
        assert "request_id" in log_entry

    def test_request_id_from_context_var(self, capsys):
        setup_logging("book_service", "INFO")
        token = request_id_ctx.set("test-request-123")
        try:
            logger = logging.getLogger("test_module")
            logger.info("Correlated log")

            captured = capsys.readouterr()
            log_entry = json.loads(captured.out.strip())
            assert log_entry["request_id"] == "test-request-123"
        finally:
            request_id_ctx.reset(token)

    def test_respects_log_level_debug(self, capsys):
        setup_logging("book_service", "DEBUG")
        logger = logging.getLogger("test_debug")
        logger.debug("Debug message")

        captured = capsys.readouterr()
        assert "Debug message" in captured.out

    def test_suppresses_below_configured_level(self, capsys):
        setup_logging("book_service", "WARNING")
        logger = logging.getLogger("test_suppress")
        logger.info("Should not appear")

        captured = capsys.readouterr()
        assert captured.out == ""

    def test_output_is_single_line_json(self, capsys):
        setup_logging("book_service", "INFO")
        logger = logging.getLogger("test_single_line")
        logger.info("Message with\nnewline")

        captured = capsys.readouterr()
        lines = captured.out.strip().split("\n")
        assert len(lines) == 1
        # Verify it's valid JSON
        log_entry = json.loads(lines[0])
        assert "newline" in log_entry["message"]

    def test_empty_request_id_when_no_context(self, capsys):
        setup_logging("book_service", "INFO")
        logger = logging.getLogger("test_empty_rid")
        logger.info("No request context")

        captured = capsys.readouterr()
        log_entry = json.loads(captured.out.strip())
        assert log_entry["request_id"] == ""
