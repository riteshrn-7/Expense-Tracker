"""Application settings, loaded from environment variables (prefix ``EXPENSE_``)."""

from functools import lru_cache
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_prefix="EXPENSE_", env_file=".env", extra="ignore")

    app_name: str = "Expense Tracker API"
    app_version: str = "0.1.0"
    api_prefix: str = "/api/v1"

    data_dir: Path = Path("./data")
    max_upload_mb: int = 10
    max_rows: int = 100_000
    allowed_extensions: tuple[str, ...] = (".csv", ".xlsx", ".xls", ".json")

    currency_code: str = "INR"
    currency_symbol: str = "₹"

    cors_origins: list[str] = ["http://localhost:5173"]

    @property
    def max_upload_bytes(self) -> int:
        return self.max_upload_mb * 1024 * 1024


@lru_cache
def get_settings() -> Settings:
    return Settings()
