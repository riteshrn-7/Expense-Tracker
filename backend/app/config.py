"""Application settings, overridable through EXPENSE_* environment variables."""

from functools import lru_cache
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict

APP_VERSION = "1.0.0"
DEFAULT_FRONTEND_DIR = Path(__file__).resolve().parents[2] / "frontend"


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_prefix="EXPENSE_", env_file=".env", extra="ignore")

    max_upload_mb: int = 10
    max_rows: int = 100_000
    dataset_ttl_minutes: int = 120
    max_datasets: int = 50
    currency_code: str = "INR"
    currency_symbol: str = "₹"
    cors_origins: list[str] = ["http://localhost:5173", "http://127.0.0.1:5173"]
    frontend_dir: Path | None = DEFAULT_FRONTEND_DIR  # set EXPENSE_FRONTEND_DIR="" to disable

    @property
    def max_upload_bytes(self) -> int:
        return self.max_upload_mb * 1024 * 1024


@lru_cache
def get_settings() -> Settings:
    return Settings()
