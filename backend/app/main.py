"""FastAPI application factory."""

from fastapi import APIRouter, FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles

from app.config import APP_VERSION, Settings, get_settings
from app.errors import register_error_handlers
from app.routers import analytics, datasets, reports
from app.store import DatasetStore

api = APIRouter(prefix="/api/v1")


@api.get("/health", tags=["system"])
def health() -> dict:
    return {"status": "ok", "version": APP_VERSION}


api.include_router(datasets.router)
api.include_router(analytics.router)
api.include_router(reports.router)


def create_app(settings: Settings | None = None) -> FastAPI:
    settings = settings or get_settings()
    app = FastAPI(title="Expense Tracker API", version=APP_VERSION)
    app.state.settings = settings
    app.state.store = DatasetStore(settings.dataset_ttl_minutes * 60, settings.max_datasets)
    if settings.cors_origins:
        app.add_middleware(
            CORSMiddleware,
            allow_origins=settings.cors_origins,
            allow_methods=["GET", "POST", "DELETE"],
            allow_headers=["*"],
            expose_headers=["Content-Disposition"],
        )
    register_error_handlers(app)
    app.include_router(api)
    if settings.frontend_dir and settings.frontend_dir.is_dir():
        # Mounted last so every /api/v1 route wins; gives one-command local runs.
        app.mount("/", StaticFiles(directory=settings.frontend_dir, html=True), name="frontend")
    return app


app = create_app()
