"""File-based repository: one folder per dataset, Parquet for frames, JSON for metadata."""

import json
import re
import shutil
import uuid
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import pandas as pd

from app.core.exceptions import DatasetNotCleanedError, DatasetNotFoundError
from app.repositories.base import DatasetRepository
from app.schemas.dataset import DatasetMetadata, DatasetStatus, FileFormat

_ID_PATTERN = re.compile(r"^[0-9a-f]{32}$")


class FileDatasetRepository(DatasetRepository):
    def __init__(self, base_dir: Path) -> None:
        self._root = Path(base_dir) / "datasets"
        self._root.mkdir(parents=True, exist_ok=True)

    # -- helpers ---------------------------------------------------------
    def _dir(self, dataset_id: str) -> Path:
        # Strict ID check also blocks path traversal such as "../../etc".
        if not _ID_PATTERN.fullmatch(dataset_id):
            raise DatasetNotFoundError(
                f"Dataset '{dataset_id}' was not found.", {"dataset_id": dataset_id}
            )
        path = self._root / dataset_id
        if not path.is_dir():
            raise DatasetNotFoundError(
                f"Dataset '{dataset_id}' was not found.", {"dataset_id": dataset_id}
            )
        return path

    @staticmethod
    def _write_json(path: Path, payload: Any) -> None:
        tmp = path.with_suffix(path.suffix + ".tmp")
        tmp.write_text(json.dumps(payload, default=str), encoding="utf-8")
        tmp.replace(path)

    def _write_meta(self, folder: Path, meta: DatasetMetadata) -> None:
        self._write_json(folder / "meta.json", meta.model_dump(mode="json"))

    # -- interface -------------------------------------------------------
    def create(self, filename: str, file_format: FileFormat, raw: pd.DataFrame) -> DatasetMetadata:
        dataset_id = uuid.uuid4().hex
        folder = self._root / dataset_id
        folder.mkdir(parents=True)
        now = datetime.now(UTC)
        meta = DatasetMetadata(
            dataset_id=dataset_id,
            filename=filename,
            format=file_format,
            row_count=len(raw),
            columns=[str(c) for c in raw.columns],
            created_at=now,
            updated_at=now,
        )
        raw.to_parquet(folder / "raw.parquet", index=False)
        self._write_meta(folder, meta)
        return meta

    def get(self, dataset_id: str) -> DatasetMetadata:
        folder = self._dir(dataset_id)
        return DatasetMetadata.model_validate_json((folder / "meta.json").read_text("utf-8"))

    def load_raw(self, dataset_id: str) -> pd.DataFrame:
        return pd.read_parquet(self._dir(dataset_id) / "raw.parquet")

    def save_cleaned(
        self, dataset_id: str, cleaned: pd.DataFrame, report: dict[str, Any]
    ) -> DatasetMetadata:
        folder = self._dir(dataset_id)
        meta = self.get(dataset_id)
        cleaned.to_parquet(folder / "cleaned.parquet", index=False)
        self._write_json(folder / "cleaning_report.json", report)
        meta = meta.model_copy(
            update={
                "status": DatasetStatus.CLEANED,
                "cleaned_row_count": len(cleaned),
                "updated_at": datetime.now(UTC),
            }
        )
        self._write_meta(folder, meta)
        return meta

    def load_cleaned(self, dataset_id: str) -> pd.DataFrame:
        path = self._dir(dataset_id) / "cleaned.parquet"
        if not path.exists():
            raise DatasetNotCleanedError(
                "Dataset has not been cleaned yet. Call POST /datasets/{id}/clean first.",
                {"dataset_id": dataset_id},
            )
        return pd.read_parquet(path)

    def load_cleaning_report(self, dataset_id: str) -> dict[str, Any]:
        path = self._dir(dataset_id) / "cleaning_report.json"
        if not path.exists():
            raise DatasetNotCleanedError(
                "Dataset has not been cleaned yet.", {"dataset_id": dataset_id}
            )
        return json.loads(path.read_text("utf-8"))

    def delete(self, dataset_id: str) -> None:
        shutil.rmtree(self._dir(dataset_id))
