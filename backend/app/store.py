"""Thread-safe in-memory dataset store with TTL expiry and a capacity cap."""

import threading
import time
import uuid
from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import UTC, datetime

import pandas as pd

from app.errors import DatasetNotFound, ReportNotFound

MAX_REPORTS_PER_DATASET = 5


@dataclass
class Report:
    id: str
    dataset_id: str
    filename: str
    pdf: bytes
    created_at: datetime


@dataclass
class Dataset:
    id: str
    filename: str
    fmt: str
    raw: pd.DataFrame
    column_mapping: dict[str, str]
    warnings: list[str]
    created_at: datetime
    updated_at: datetime
    clean: pd.DataFrame | None = None
    cleaning_report: dict | None = None
    reports: dict[str, Report] = field(default_factory=dict, repr=False)
    last_access: float = field(default=0.0, repr=False)

    @property
    def status(self) -> str:
        return "cleaned" if self.clean is not None else "uploaded"

    @property
    def row_count(self) -> int:
        """Rows in the raw upload."""
        return len(self.raw)

    @property
    def cleaned_row_count(self) -> int | None:
        return None if self.clean is None else len(self.clean)


class DatasetStore:
    def __init__(
        self, ttl_seconds: float, max_datasets: int, clock: Callable[[], float] = time.monotonic
    ):
        self._ttl = ttl_seconds
        self._max = max_datasets
        self._clock = clock
        self._items: dict[str, Dataset] = {}
        self._lock = threading.RLock()

    def _evict_expired(self) -> None:
        now = self._clock()
        for key in [k for k, d in self._items.items() if now - d.last_access > self._ttl]:
            del self._items[key]

    def add(
        self,
        *,
        filename: str,
        fmt: str,
        raw: pd.DataFrame,
        column_mapping: dict[str, str],
        warnings: list[str],
    ) -> Dataset:
        with self._lock:
            self._evict_expired()
            while len(self._items) >= self._max:  # drop the least recently used
                oldest = min(self._items.values(), key=lambda d: d.last_access)
                del self._items[oldest.id]
            now = datetime.now(UTC)
            ds = Dataset(
                id=uuid.uuid4().hex,
                filename=filename,
                fmt=fmt,
                raw=raw,
                column_mapping=column_mapping,
                warnings=warnings,
                created_at=now,
                updated_at=now,
                last_access=self._clock(),
            )
            self._items[ds.id] = ds
            return ds

    def get(self, dataset_id: str) -> Dataset:
        with self._lock:
            self._evict_expired()
            ds = self._items.get(dataset_id)
            if ds is None:
                raise DatasetNotFound(
                    "That dataset does not exist or has expired. Upload the file again.",
                    {"dataset_id": dataset_id},
                )
            ds.last_access = self._clock()
            return ds

    def set_clean(self, dataset_id: str, clean: pd.DataFrame, report: dict) -> Dataset:
        with self._lock:
            ds = self.get(dataset_id)
            ds.clean, ds.cleaning_report = clean, report
            ds.updated_at = datetime.now(UTC)
            return ds

    def delete(self, dataset_id: str) -> None:
        with self._lock:
            self.get(dataset_id)
            del self._items[dataset_id]

    def list(self) -> list[Dataset]:
        with self._lock:
            self._evict_expired()
            return sorted(self._items.values(), key=lambda d: d.created_at, reverse=True)

    def add_report(self, dataset_id: str, filename: str, pdf: bytes) -> Report:
        with self._lock:
            ds = self.get(dataset_id)
            report = Report(uuid.uuid4().hex, ds.id, filename, pdf, datetime.now(UTC))
            ds.reports[report.id] = report
            while len(ds.reports) > MAX_REPORTS_PER_DATASET:  # keep memory bounded
                del ds.reports[next(iter(ds.reports))]
            return report

    def get_report(self, report_id: str) -> Report:
        with self._lock:
            self._evict_expired()
            for ds in self._items.values():
                if report_id in ds.reports:
                    ds.last_access = self._clock()
                    return ds.reports[report_id]
            raise ReportNotFound(
                "That report does not exist or has expired. Generate it again.",
                {"report_id": report_id},
            )
