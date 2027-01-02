"""Dataset endpoints: upload, metadata, preview, delete, clean and cleaning report."""

from pathlib import PurePath
from typing import Annotated, Literal

from fastapi import APIRouter, Form, Query, Response, UploadFile

from app.deps import SettingsDep, StoreDep
from app.errors import DatasetAlreadyCleaned, DatasetNotCleaned
from app.schemas import (
    CleaningReport,
    CleanRequest,
    DatasetList,
    DatasetMetadata,
    PreviewResponse,
)
from app.services.cleaner import CleanOptions, clean_table
from app.services.parser import parse_file
from app.services.schema import CANONICAL
from app.services.validator import ROW_COLUMN, validate_table
from app.store import Dataset, DatasetStore

router = APIRouter(prefix="/datasets", tags=["datasets"])


def metadata(ds: Dataset) -> dict:
    frame = ds.clean if ds.clean is not None else ds.raw
    return {
        "dataset_id": ds.id,
        "filename": ds.filename,
        "format": ds.fmt,
        "status": ds.status,
        "row_count": ds.row_count,
        "columns": [c for c in frame.columns if c in CANONICAL],
        "cleaned_row_count": ds.cleaned_row_count,
        "column_mapping": ds.column_mapping,
        "warnings": ds.warnings,
        "created_at": ds.created_at,
        "updated_at": ds.updated_at,
        "cleaning": ds.cleaning_report,
    }


def records(df, limit: int, offset: int = 0) -> list[dict]:
    view = df.iloc[offset : offset + limit].drop(columns=[ROW_COLUMN], errors="ignore").copy()
    if "date" in view.columns and str(view["date"].dtype).startswith("datetime"):
        view["date"] = view["date"].dt.strftime("%Y-%m-%d")
    return view.to_dict(orient="records")


def apply_cleaning(store: DatasetStore, ds: Dataset, options: CleanOptions) -> Dataset:
    clean, report = clean_table(ds.raw, options)
    return store.set_clean(ds.id, clean, report)


def cleaned(ds: Dataset) -> Dataset:
    """Return ``ds`` if it has been cleaned, otherwise raise the contract's 409."""
    if ds.clean is None:
        raise DatasetNotCleaned(
            "Clean this dataset first: POST /api/v1/datasets/{id}/clean.",
            {"dataset_id": ds.id, "status": ds.status},
        )
    return ds


@router.post("", response_model=DatasetMetadata, status_code=201, summary="Upload an expense file")
async def upload(
    file: UploadFile,
    settings: SettingsDep,
    store: StoreDep,
    auto_clean: Annotated[bool, Form()] = False,
):
    filename = PurePath(file.filename or "").name  # never trust client-supplied paths
    content = await file.read(settings.max_upload_bytes + 1)  # one byte over the cap is enough
    table = parse_file(filename, content, settings.max_upload_bytes)
    validated = validate_table(table, settings.max_rows)
    ds = store.add(
        filename=filename,
        fmt=table.fmt,
        raw=validated.df,
        column_mapping=validated.column_mapping,
        warnings=validated.warnings,
    )
    if auto_clean:
        try:
            ds = apply_cleaning(store, ds, CleanOptions())
        except Exception:
            store.delete(ds.id)  # do not leave an unusable dataset behind
            raise
    return metadata(ds)


@router.get("", response_model=DatasetList)
def list_datasets(store: StoreDep) -> dict:
    return {"datasets": [metadata(d) for d in store.list()]}


@router.get("/{dataset_id}", response_model=DatasetMetadata)
def get_dataset(dataset_id: str, store: StoreDep):
    return metadata(store.get(dataset_id))


@router.delete("/{dataset_id}", status_code=204)
def delete_dataset(dataset_id: str, store: StoreDep) -> Response:
    store.delete(dataset_id)
    return Response(status_code=204)


@router.get("/{dataset_id}/preview", response_model=PreviewResponse)
def preview(
    dataset_id: str,
    store: StoreDep,
    limit: Annotated[int, Query(ge=1, le=500)] = 50,
    offset: Annotated[int, Query(ge=0)] = 0,
    source: Literal["raw", "cleaned"] = "raw",
) -> dict:
    ds = store.get(dataset_id)
    frame = cleaned(ds).clean if source == "cleaned" else ds.raw
    return {
        "dataset_id": ds.id,
        "source": source,
        "total_rows": len(frame),
        "limit": limit,
        "offset": offset,
        "columns": [c for c in frame.columns if c in CANONICAL],
        "rows": records(frame, limit, offset),
    }


@router.post("/{dataset_id}/clean", response_model=CleaningReport)
def clean(dataset_id: str, store: StoreDep, body: CleanRequest | None = None):
    ds = store.get(dataset_id)
    if ds.clean is not None:
        raise DatasetAlreadyCleaned(
            "This dataset has already been cleaned.", {"dataset_id": dataset_id}
        )
    body = body or CleanRequest()
    options = CleanOptions(
        dayfirst=body.dayfirst,
        drop_duplicates=body.drop_duplicates,
        default_category=body.default_category,
    )
    return apply_cleaning(store, ds, options).cleaning_report


@router.get("/{dataset_id}/cleaning-report", response_model=CleaningReport)
def cleaning_report(dataset_id: str, store: StoreDep):
    return cleaned(store.get(dataset_id)).cleaning_report
