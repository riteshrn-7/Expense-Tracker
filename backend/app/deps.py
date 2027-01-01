"""FastAPI dependencies shared by routers."""

from typing import Annotated

from fastapi import Depends, Request

from app.config import Settings
from app.store import DatasetStore


def get_app_settings(request: Request) -> Settings:
    return request.app.state.settings


def get_store(request: Request) -> DatasetStore:
    return request.app.state.store


SettingsDep = Annotated[Settings, Depends(get_app_settings)]
StoreDep = Annotated[DatasetStore, Depends(get_store)]
