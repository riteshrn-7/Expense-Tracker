"""Turn an uploaded file into a raw, all-text DataFrame.

Ingestion deliberately does *no* interpretation of values. Every cell is kept as text (or
missing) so the cleaning stage is the single place where dates and amounts are parsed.
"""

import csv
import io
import json
from collections.abc import Callable
from pathlib import PurePath
from typing import Any

import pandas as pd

from app.core.exceptions import (
    EmptyFileError,
    FileTooLargeError,
    UnreadableFileError,
    UnsupportedFileTypeError,
)
from app.schemas.dataset import FileFormat

_CSV_DELIMITERS = ",;\t|"
_XLSX_MAGIC = b"PK\x03\x04"  # .xlsx is a zip container
_XLS_MAGIC = b"\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1"  # legacy OLE2 container
_JSON_WRAPPER_KEYS = ("expenses", "data", "records", "items", "transactions")


def detect_format(filename: str, allowed: tuple[str, ...]) -> FileFormat:
    """Resolve the file format from its extension, rejecting anything not allowed."""
    suffix = PurePath(filename or "").suffix.lower()
    if suffix not in allowed:
        raise UnsupportedFileTypeError(
            f"Unsupported file type '{suffix or 'none'}'. Allowed: {', '.join(allowed)}.",
            {"extension": suffix, "allowed": list(allowed)},
        )
    return FileFormat(suffix.lstrip("."))


def _decode(content: bytes) -> str:
    if b"\x00" in content[:4096]:
        raise UnreadableFileError("File looks binary, not text.")
    try:
        return content.decode("utf-8-sig")
    except UnicodeDecodeError:
        return content.decode("latin-1")


def _to_text_frame(df: pd.DataFrame) -> pd.DataFrame:
    """Normalise headers, stringify every cell, keep missing values as None.

    Rows that are blank in every column are dropped here so CSV, Excel and JSON uploads of the
    same data always report the same row count (Excel readers skip blank rows on their own).
    """
    df = df.copy()
    df.columns = [str(c).strip() for c in df.columns]
    df = df.map(lambda v: None if pd.isna(v) else str(v)).dropna(how="all")
    empty_columns = [c for c in df.columns if df[c].isna().all()]
    return df.drop(columns=empty_columns).reset_index(drop=True)


def _parse_csv(content: bytes) -> pd.DataFrame:
    text = _decode(content)
    try:
        delimiter = csv.Sniffer().sniff(text[:4096], delimiters=_CSV_DELIMITERS).delimiter
    except csv.Error:
        delimiter = ","
    try:
        return pd.read_csv(io.StringIO(text), sep=delimiter, dtype=str)
    except (pd.errors.ParserError, pd.errors.EmptyDataError) as exc:
        raise UnreadableFileError(f"Could not parse CSV: {exc}") from exc


def _extract_records(payload: Any) -> list[Any]:
    if isinstance(payload, list):
        return payload
    if isinstance(payload, dict):
        for key in _JSON_WRAPPER_KEYS:
            if isinstance(payload.get(key), list):
                return payload[key]
        lists = [v for v in payload.values() if isinstance(v, list)]
        if len(lists) == 1:
            return lists[0]
    raise UnreadableFileError(
        "JSON must be a list of expense objects, or an object containing one such list."
    )


def _parse_json(content: bytes) -> pd.DataFrame:
    try:
        payload = json.loads(_decode(content))
    except json.JSONDecodeError as exc:
        raise UnreadableFileError(f"Invalid JSON: {exc.msg} (line {exc.lineno}).") from exc
    records = _extract_records(payload)
    if not all(isinstance(r, dict) for r in records):
        raise UnreadableFileError("Every JSON record must be an object with named fields.")
    return pd.json_normalize(records) if records else pd.DataFrame()


def _parse_excel(content: bytes, file_format: FileFormat) -> pd.DataFrame:
    """Read the first non-empty sheet. Content is verified by signature, not just extension."""
    magic, engine = (
        (_XLSX_MAGIC, "openpyxl") if file_format == FileFormat.XLSX else (_XLS_MAGIC, "calamine")
    )
    if not content.startswith(magic):
        raise UnreadableFileError(
            f"File content does not look like a valid .{file_format} workbook.",
            {"expected_format": file_format.value},
        )
    try:
        sheets = pd.read_excel(io.BytesIO(content), sheet_name=None, dtype=str, engine=engine)
    except Exception as exc:  # noqa: BLE001 - parser libraries raise many unrelated types
        raise UnreadableFileError(f"Could not read workbook: {exc}") from exc
    for frame in sheets.values():
        if not frame.empty:
            return frame
    return pd.DataFrame()


_PARSERS: dict[FileFormat, Callable[[bytes], pd.DataFrame]] = {
    FileFormat.CSV: _parse_csv,
    FileFormat.JSON: _parse_json,
    FileFormat.XLSX: lambda content: _parse_excel(content, FileFormat.XLSX),
    FileFormat.XLS: lambda content: _parse_excel(content, FileFormat.XLS),
}


def parse_upload(
    filename: str, content: bytes, *, allowed: tuple[str, ...], max_rows: int
) -> tuple[FileFormat, pd.DataFrame]:
    """Validate and parse an upload. Raises ``AppError`` subclasses for client mistakes."""
    file_format = detect_format(filename, allowed)
    if not content or not content.strip():
        raise EmptyFileError("The uploaded file is empty.")
    parser = _PARSERS.get(file_format)
    if parser is None:
        raise UnsupportedFileTypeError(f"Format '{file_format}' is not supported yet.")

    frame = _to_text_frame(parser(content))
    if frame.empty or len(frame.columns) == 0:
        raise EmptyFileError("The file contains no data rows.")
    if len(frame) > max_rows:
        raise FileTooLargeError(
            f"File has {len(frame)} rows; the maximum is {max_rows}.",
            {"rows": len(frame), "max_rows": max_rows},
        )
    return file_format, frame
