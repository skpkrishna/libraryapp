"""Book Service configuration via pydantic-settings."""

from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Book Service settings loaded from environment variables and .env file."""

    # Database
    database_url: str = "postgresql+asyncpg://user:pass@localhost:5432/book_db"
    db_pool_size: int = 20
    db_max_overflow: int = 10

    # Valkey
    valkey_url: str = "redis://localhost:6379/0"

    # JWT
    jwt_secret_key: str = "change-me-in-production"
    jwt_algorithm: str = "HS256"
    jwt_expiration_minutes: int = 60

    # gRPC server
    grpc_port: int = 50051

    # Logging
    log_level: str = "INFO"

    # Cache
    book_cache_ttl_seconds: int = 300
    idempotency_ttl_seconds: int = 86400

    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8")


@lru_cache
def get_settings() -> Settings:
    """Return a cached Settings instance."""
    return Settings()
