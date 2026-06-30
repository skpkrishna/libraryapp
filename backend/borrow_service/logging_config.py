"""Structured JSON logging configuration for borrow_service."""

import logging
import sys
from datetime import datetime, timezone

from pythonjsonlogger import jsonlogger

from borrow_service.correlation import request_id_ctx


class ServiceJsonFormatter(jsonlogger.JsonFormatter):
    """Custom JSON formatter that adds service_name and request_id fields."""

    def __init__(self, service_name: str, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.service_name = service_name

    def add_fields(self, log_record: dict, record: logging.LogRecord, message_dict: dict) -> None:
        super().add_fields(log_record, record, message_dict)
        log_record["timestamp"] = datetime.now(timezone.utc).isoformat()
        log_record["level"] = record.levelname
        log_record["service_name"] = self.service_name
        log_record["module"] = record.module
        log_record["message"] = record.getMessage()
        log_record["request_id"] = request_id_ctx.get("")

        # Remove default fields that duplicate our custom ones
        log_record.pop("levelname", None)
        log_record.pop("name", None)


def setup_logging(service_name: str, log_level: str = "INFO") -> None:
    """Configure Python's root logger with a JSON formatter.

    Args:
        service_name: Name of the service (e.g., "borrow_service").
        log_level: Minimum log level (DEBUG, INFO, WARNING, ERROR, CRITICAL).
    """
    formatter = ServiceJsonFormatter(service_name)

    handler = logging.StreamHandler(stream=sys.stdout)
    handler.setFormatter(formatter)

    root_logger = logging.getLogger()
    root_logger.handlers.clear()
    root_logger.addHandler(handler)
    root_logger.setLevel(getattr(logging, log_level.upper(), logging.INFO))
