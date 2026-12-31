"""FastAPI application factory."""
from fastapi import APIRouter, FastAPI

from app.config import APP_VERSION

api = APIRouter(prefix="/api")


@api.get("/health", tags=["system"])
def health() -> dict:
    return {"status": "ok", "version": APP_VERSION}


def create_app() -> FastAPI:
    app = FastAPI(title="Expense Tracker API", version=APP_VERSION)
    app.include_router(api)
    return app


app = create_app()
