import json
from pathlib import PurePath
from typing import Annotated, Literal

from fastapi import APIRouter, Query, Response, UploadFile
from fastapi.concurrency import run_in_threadpool

from app.api.deps import RepositoryDep, SettingsDep
from app.core.exceptions import FileTooLargeError
from app.schemas.dataset import DatasetMetadata, PreviewResponse
from app.schemas.errors import ErrorResponse
from app.services.ingestion import detect_format, parse_upload

router = APIRouter(prefix="/datasets", tags=["datasets"])

_UPLOAD_ERRORS = {
    413: {"model": ErrorResponse, "description": "File or row count exceeds the limit."},
    415: {"model": ErrorResponse, "description": "Unsupported file type."},
    422: {"model": ErrorResponse, "description": "Empty, unreadable or invalid file."},
}
_NOT_FOUND = {404: {"model": ErrorResponse, "description": "Dataset not found."}}
_CHUNK = 1024 * 1024


async def _read_limited(upload: UploadFile, limit: int) -> bytes:
    """Read the upload in chunks, aborting as soon as it exceeds ``limit`` bytes."""
    data = bytearray()
    while chunk := await upload.read(_CHUNK):
        data.extend(chunk)
        if len(data) > limit:
            raise FileTooLargeError(
                f"File exceeds the {limit // (1024 * 1024)} MB upload limit.",
                {"max_bytes": limit},
            )
    return bytes(data)


@router.post(
    "",
    response_model=DatasetMetadata,
    status_code=201,
    responses=_UPLOAD_ERRORS,
    summary="Upload a CSV, Excel (.xlsx/.xls) or JSON expense file",
)
async def upload_dataset(
    file: UploadFile,
    settings: SettingsDep,
    repo: RepositoryDep,
) -> DatasetMetadata:
    filename = PurePath(file.filename or "").name  # never trust client-supplied paths
    detect_format(filename, settings.allowed_extensions)  # reject bad types before reading
    content = await _read_limited(file, settings.max_upload_bytes)
    file_format, frame = await run_in_threadpool(
        parse_upload,
        filename,
        content,
        allowed=settings.allowed_extensions,
        max_rows=settings.max_rows,
    )
    return repo.create(filename, file_format, frame)


@router.get(
    "/{dataset_id}", response_model=DatasetMetadata, responses=_NOT_FOUND, summary="Dataset status"
)
def get_dataset(dataset_id: str, repo: RepositoryDep) -> DatasetMetadata:
    return repo.get(dataset_id)


@router.get(
    "/{dataset_id}/preview",
    response_model=PreviewResponse,
    responses=_NOT_FOUND,
    summary="First rows of the raw or cleaned data",
)
def preview_dataset(
    dataset_id: str,
    repo: RepositoryDep,
    limit: Annotated[int, Query(ge=1, le=100)] = 10,
    source: Literal["raw", "cleaned"] = "raw",
) -> PreviewResponse:
    frame = repo.load_raw(dataset_id) if source == "raw" else repo.load_cleaned(dataset_id)
    head = frame.head(limit)
    rows = json.loads(head.to_json(orient="records", date_format="iso"))
    return PreviewResponse(
        dataset_id=dataset_id,
        source=source,
        total_rows=len(frame),
        columns=[str(c) for c in frame.columns],
        rows=rows,
    )


@router.delete("/{dataset_id}", status_code=204, responses=_NOT_FOUND, summary="Delete a dataset")
def delete_dataset(dataset_id: str, repo: RepositoryDep) -> Response:
    repo.delete(dataset_id)
    return Response(status_code=204)
