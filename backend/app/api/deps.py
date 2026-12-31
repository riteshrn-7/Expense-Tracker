"""FastAPI dependencies. Tests override these to inject temporary storage and settings."""

from typing import Annotated

from fastapi import Depends

from app.core.config import Settings, get_settings
from app.repositories.base import DatasetRepository
from app.repositories.file_repository import FileDatasetRepository


def get_repository(settings: Annotated[Settings, Depends(get_settings)]) -> DatasetRepository:
    return FileDatasetRepository(settings.data_dir)


SettingsDep = Annotated[Settings, Depends(get_settings)]
RepositoryDep = Annotated[DatasetRepository, Depends(get_repository)]
