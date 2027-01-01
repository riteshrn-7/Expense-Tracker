"""Application settings, overridable through EXPENSE_* environment variables."""

from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict

APP_VERSION = "1.0.0"


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_prefix="EXPENSE_", env_file=".env", extra="ignore")

    max_upload_mb: int = 10
    max_rows: int = 200_000
    dataset_ttl_minutes: int = 120
    max_datasets: int = 50
    default_currency: str = "USD"
    cors_origins: list[str] = []

    @property
    def max_upload_bytes(self) -> int:
        return self.max_upload_mb * 1024 * 1024


@lru_cache
def get_settings() -> Settings:
    return Settings()
