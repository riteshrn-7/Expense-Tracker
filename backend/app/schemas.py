"""Pydantic models: the API contract in code (see docs/API.md)."""

from datetime import datetime
from typing import Any

from pydantic import BaseModel, Field


class DateRange(BaseModel):
    start: str
    end: str


class CleaningReport(BaseModel):
    rows_before: int
    rows_after: int
    dropped: dict[str, int]
    dropped_rows: list[dict[str, Any]]
    dropped_rows_truncated: bool
    fixes: dict[str, int]
    date_range: DateRange


class CleanRequest(BaseModel):
    dayfirst: bool = False
    drop_duplicates: bool = True
    default_category: str = Field(default="Uncategorized", max_length=60)


class DatasetInfo(BaseModel):
    dataset_id: str
    filename: str
    format: str
    status: str
    rows: int
    columns: list[str]
    column_mapping: dict[str, str]
    warnings: list[str]
    created_at: datetime
    cleaning: CleaningReport | None = None


class UploadResponse(DatasetInfo):
    preview: list[dict[str, Any]]
