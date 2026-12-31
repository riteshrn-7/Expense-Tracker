"""Upload and dataset management endpoints."""
from fastapi import APIRouter, Depends, File, Form, Request, UploadFile

from app.config import Settings
from app.deps import get_app_settings, get_store
from app.schemas import UploadResponse
from app.services.cleaner import CleanOptions, clean_table
from app.services.parser import parse_file
from app.services.schema import CANONICAL
from app.services.validator import ROW_COLUMN, validate_table
from app.store import Dataset, DatasetStore

router = APIRouter(prefix="/datasets", tags=["datasets"])
upload_router = APIRouter(tags=["datasets"])

PREVIEW_ROWS = 10


def info_dict(ds: Dataset) -> dict:
    frame = ds.clean if ds.clean is not None else ds.raw
    return {
        "dataset_id": ds.id,
        "filename": ds.filename,
        "format": ds.fmt,
        "status": ds.status,
        "rows": ds.rows,
        "columns": [c for c in frame.columns if c in CANONICAL],
        "column_mapping": ds.column_mapping,
        "warnings": ds.warnings,
        "created_at": ds.created_at,
        "cleaning": ds.cleaning_report,
    }


def records(df, limit: int, offset: int = 0) -> list[dict]:
    view = df.iloc[offset: offset + limit].drop(columns=[ROW_COLUMN], errors="ignore").copy()
    if "date" in view.columns and str(view["date"].dtype).startswith("datetime"):
        view["date"] = view["date"].dt.strftime("%Y-%m-%d")
    return view.to_dict(orient="records")


def apply_cleaning(store: DatasetStore, ds: Dataset, options: CleanOptions) -> Dataset:
    clean, report = clean_table(ds.raw, options)
    return store.set_clean(ds.id, clean, report)


@upload_router.post("/upload", response_model=UploadResponse, status_code=201)
async def upload(
    file: UploadFile = File(...),
    auto_clean: bool = Form(False),
    settings: Settings = Depends(get_app_settings),
    store: DatasetStore = Depends(get_store),
):
    content = await file.read(settings.max_upload_bytes + 1)  # one byte over the cap is enough to reject
    table = parse_file(file.filename, content, settings.max_upload_bytes)
    validated = validate_table(table, settings.max_rows)
    ds = store.add(
        filename=file.filename or "upload",
        fmt=table.fmt,
        raw=validated.df,
        column_mapping=validated.column_mapping,
        warnings=validated.warnings,
    )
    preview = records(ds.raw, PREVIEW_ROWS)
    if auto_clean:
        try:
            ds = apply_cleaning(store, ds, CleanOptions())
        except Exception:
            store.delete(ds.id)  # do not leave an unusable dataset behind
            raise
    return {**info_dict(ds), "preview": preview}
