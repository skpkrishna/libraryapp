"""Celery application configuration for Borrow Service background tasks."""

from celery import Celery
from celery.schedules import crontab

from borrow_service.config import get_settings

settings = get_settings()

celery_app = Celery(
    "borrow_service",
    broker=settings.valkey_url,
    backend=settings.valkey_url,
)

celery_app.conf.update(
    task_serializer="json",
    accept_content=["json"],
    result_serializer="json",
    timezone="UTC",
    enable_utc=True,
    # Default retry policy: max 3 retries, 60-second delay between attempts
    task_default_retry_delay=60,
    task_max_retries=3,
)

# Celery Beat schedule
celery_app.conf.beat_schedule = {
    "detect-overdue-books": {
        "task": "borrow_service.tasks.overdue_task.detect_overdue_books",
        "schedule": 3600.0,  # Every hour (Requirement 7.1)
    },
    "send-due-date-reminders": {
        "task": "borrow_service.tasks.notification_task.send_due_date_reminders",
        "schedule": crontab(hour=8, minute=0),  # Once daily at 8:00 AM UTC (Requirement 12.1)
    },
}

celery_app.autodiscover_tasks(["borrow_service.tasks"])
