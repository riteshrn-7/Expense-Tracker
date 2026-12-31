from datetime import datetime
from enum import StrEnum

from pydantic import BaseModel, Field


class FileFormat(StrEnum):
    CSV = "csv"
    XLSX = "xlsx"
    XLS = "xls"
    JSON = "json"


class DatasetStatus(StrEnum):
    UPLOADED = "uploaded"
    CLEANED = "cleaned"


class DatasetMetadata(BaseModel):
    dataset_id: str
    filename: str
    format: FileFormat
    status: DatasetStatus = DatasetStatus.UPLOADED
    row_count: int = Field(ge=0, description="Rows in the raw upload.")
    columns: list[str] = Field(description="Column names found in the raw upload.")
    cleaned_row_count: int | None = Field(default=None, description="Rows kept after cleaning.")
    created_at: datetime
    updated_at: datetime


class PreviewResponse(BaseModel):
    dataset_id: str
    source: str = Field(description="'raw' or 'cleaned'.")
    total_rows: int
    columns: list[str]
    rows: list[dict[str, object | None]]
