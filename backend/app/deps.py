"""FastAPI dependencies shared by routers."""
from fastapi import Request

from app.config import Settings
from app.store import DatasetStore


def get_app_settings(request: Request) -> Settings:
    return request.app.state.settings


def get_store(request: Request) -> DatasetStore:
    return request.app.state.store
