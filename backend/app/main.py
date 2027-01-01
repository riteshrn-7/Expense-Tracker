"""FastAPI application factory."""

from fastapi import APIRouter, FastAPI

from app.config import APP_VERSION, Settings, get_settings
from app.errors import register_error_handlers
from app.routers import datasets
from app.store import DatasetStore

api = APIRouter(prefix="/api")


@api.get("/health", tags=["system"])
def health() -> dict:
    return {"status": "ok", "version": APP_VERSION}


api.include_router(datasets.upload_router)
api.include_router(datasets.router)


def create_app(settings: Settings | None = None) -> FastAPI:
    settings = settings or get_settings()
    app = FastAPI(title="Expense Tracker API", version=APP_VERSION)
    app.state.settings = settings
    app.state.store = DatasetStore(settings.dataset_ttl_minutes * 60, settings.max_datasets)
    register_error_handlers(app)
    app.include_router(api)
    return app


app = create_app()
