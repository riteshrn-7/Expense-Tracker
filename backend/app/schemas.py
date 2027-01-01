"""Pydantic models: the API contract in code (see docs/api-contract.md)."""

from datetime import datetime
from typing import Any, Literal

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
    default_category: str | None = Field(
        default=None,
        max_length=60,
        description="Fill missing categories with this label instead of dropping the rows.",
    )


class DatasetMetadata(BaseModel):
    dataset_id: str
    filename: str
    format: Literal["csv", "xlsx", "xls", "json"]
    status: Literal["uploaded", "cleaned"]
    row_count: int = Field(description="Rows in the raw upload.")
    columns: list[str] = Field(description="Canonical columns found in the upload.")
    cleaned_row_count: int | None = Field(default=None, description="Rows kept after cleaning.")
    column_mapping: dict[str, str]
    warnings: list[str]
    created_at: datetime
    updated_at: datetime
    cleaning: CleaningReport | None = None


class DatasetList(BaseModel):
    datasets: list[DatasetMetadata]


class PreviewResponse(BaseModel):
    dataset_id: str
    source: Literal["raw", "cleaned"]
    total_rows: int
    limit: int
    offset: int
    columns: list[str]
    rows: list[dict[str, Any]]
