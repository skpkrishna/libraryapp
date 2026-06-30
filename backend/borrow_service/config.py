"""Borrow Service configuration via pydantic-settings."""

from decimal import Decimal
from functools import lru_cache

from pydantic import field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Borrow Service settings loaded from environment variables and .env file."""

    # Database
    database_url: str = "postgresql+asyncpg://user:pass@localhost:5432/borrow_db"
    db_pool_size: int = 20
    db_max_overflow: int = 10

    # Valkey
    valkey_url: str = "redis://localhost:6379/0"

    # JWT
    jwt_secret_key: str = "change-me-in-production"
    jwt_algorithm: str = "HS256"
    jwt_expiration_minutes: int = 60

    # gRPC (Book Service connection)
    grpc_book_service_host: str = "localhost"
    grpc_book_service_port: int = 50051
    grpc_timeout_seconds: float = 5.0

    # Borrow limits
    max_concurrent_borrows: int = 5
    borrow_duration_days: int = 14
    fine_rate_per_day: Decimal = Decimal("1.00")
    max_fine_per_record: Decimal = Decimal("500.00")
    fine_blocking_threshold: Decimal = Decimal("50.00")

    # Logging
    log_level: str = "INFO"

    # Distributed lock
    lock_timeout_seconds: float = 5.0
    lock_expiry_seconds: int = 10

    # Idempotency
    idempotency_ttl_seconds: int = 86400

    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8")

    @field_validator("fine_rate_per_day")
    @classmethod
    def validate_fine_rate(cls, v: Decimal) -> Decimal:
        """Validate fine_rate_per_day is between 0.01 and 100.00 (Requirement 7.4)."""
        if v < Decimal("0.01") or v > Decimal("100.00"):
            raise ValueError("fine_rate_per_day must be between 0.01 and 100.00")
        return v


@lru_cache
def get_settings() -> Settings:
    """Return a cached Settings instance."""
    return Settings()
