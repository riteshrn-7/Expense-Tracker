"""Storage contract. Services depend on this interface, never on a concrete store."""

from abc import ABC, abstractmethod
from typing import Any

import pandas as pd

from app.schemas.dataset import DatasetMetadata, FileFormat


class DatasetRepository(ABC):
    @abstractmethod
    def create(self, filename: str, file_format: FileFormat, raw: pd.DataFrame) -> DatasetMetadata:
        """Persist a raw upload and return its metadata (status ``uploaded``)."""

    @abstractmethod
    def get(self, dataset_id: str) -> DatasetMetadata:
        """Return metadata or raise ``DatasetNotFoundError``."""

    @abstractmethod
    def load_raw(self, dataset_id: str) -> pd.DataFrame: ...

    @abstractmethod
    def save_cleaned(
        self, dataset_id: str, cleaned: pd.DataFrame, report: dict[str, Any]
    ) -> DatasetMetadata:
        """Persist cleaned data plus its report and mark the dataset ``cleaned``."""

    @abstractmethod
    def load_cleaned(self, dataset_id: str) -> pd.DataFrame:
        """Return cleaned data or raise ``DatasetNotCleanedError``."""

    @abstractmethod
    def load_cleaning_report(self, dataset_id: str) -> dict[str, Any]:
        """Return the last cleaning report or raise ``DatasetNotCleanedError``."""

    @abstractmethod
    def delete(self, dataset_id: str) -> None: ...
