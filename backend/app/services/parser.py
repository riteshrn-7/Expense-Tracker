"""Turn uploaded bytes into a raw, all-text DataFrame.

Every parser returns values as text so the cleaner has a single code path.
Parsers never guess at meaning; they only read the file faithfully.
"""

import csv
import io
from dataclasses import dataclass, field

import pandas as pd

from app.errors import EmptyFile, ParseError


@dataclass
class ParsedTable:
    df: pd.DataFrame
    fmt: str
    warnings: list[str] = field(default_factory=list)


def to_text(value: object) -> str:
    """Render a cell value as clean text ('' for missing)."""
    if value is None:
        return ""
    if isinstance(value, float):
        if value != value:  # NaN
            return ""
        return str(int(value)) if value.is_integer() and abs(value) < 1e15 else repr(value)
    if isinstance(value, bool):
        return str(value)
    if isinstance(value, pd.Timestamp) or hasattr(value, "isoformat"):
        text = value.isoformat()
        return text[:-9] if text.endswith("T00:00:00") else text.replace("T", " ")
    return str(value)


def _decode(content: bytes) -> str:
    if content.startswith((b"\xff\xfe", b"\xfe\xff")):
        return content.decode("utf-16")
    for encoding in ("utf-8-sig", "cp1252"):
        try:
            return content.decode(encoding)
        except UnicodeDecodeError:
            continue
    return content.decode("latin-1")


def _sniff_delimiter(sample: str) -> str:
    try:
        return csv.Sniffer().sniff(sample, delimiters=",;\t|").delimiter
    except csv.Error:
        return ","


def parse_csv(content: bytes) -> ParsedTable:
    text = _decode(content)
    if not text.strip():
        raise EmptyFile("The CSV file is empty.")
    delimiter = _sniff_delimiter("\n".join(text.splitlines()[:20]))
    try:
        rows = [
            r
            for r in csv.reader(io.StringIO(text), delimiter=delimiter)
            if any(c.strip() for c in r)
        ]
    except csv.Error as exc:
        raise ParseError(f"The CSV file could not be read: {exc}") from exc
    if not rows:
        raise EmptyFile("The CSV file is empty.")

    header, body = rows[0], rows[1:]
    width = len(header)
    warnings: list[str] = []
    ragged = sum(1 for r in body if len(r) != width)
    if ragged:
        warnings.append(
            f"{ragged} row(s) had a different number of fields than the header "
            "and were padded or trimmed."
        )
    fixed = [(r + [""] * width)[:width] for r in body]
    df = pd.DataFrame(fixed, columns=[h.strip() for h in header], dtype=str)
    return ParsedTable(df=df, fmt="csv", warnings=warnings)


def _frame_from_rows(rows: list[list[str]], fmt: str, what: str) -> ParsedTable:
    rows = [r for r in rows if any(c.strip() for c in r)]
    if not rows:
        raise EmptyFile(f"The {what} contains no data.")
    header = [h.strip() for h in rows[0]]
    width = len(header)
    body = [(r + [""] * width)[:width] for r in rows[1:]]
    return ParsedTable(df=pd.DataFrame(body, columns=header, dtype=str), fmt=fmt)


def parse_xlsx(content: bytes) -> ParsedTable:
    from openpyxl import load_workbook

    try:
        wb = load_workbook(io.BytesIO(content), read_only=True, data_only=True)
    except Exception as exc:  # BadZipFile, InvalidFileException, KeyError ...
        raise ParseError("The file is not a valid .xlsx workbook.") from exc
    try:
        warnings: list[str] = []
        for ws in wb.worksheets:
            rows = [[to_text(c) for c in row] for row in ws.iter_rows(values_only=True)]
            if any(any(c.strip() for c in r) for r in rows):
                if len(wb.worksheets) > 1:
                    warnings.append(f"Only the first sheet with data ('{ws.title}') was read.")
                table = _frame_from_rows(rows, "xlsx", "worksheet")
                table.warnings = warnings
                return table
    finally:
        wb.close()
    raise EmptyFile("The workbook has no data.")


def parse_xls(content: bytes) -> ParsedTable:
    import xlrd

    try:
        book = xlrd.open_workbook(file_contents=content)
    except Exception as exc:
        raise ParseError("The file is not a valid .xls workbook.") from exc
    for sheet in book.sheets():
        rows: list[list[str]] = []
        for r in range(sheet.nrows):
            row = []
            for cell in sheet.row(r):
                if cell.ctype == xlrd.XL_CELL_DATE:
                    row.append(to_text(xlrd.xldate_as_datetime(cell.value, book.datemode)))
                elif cell.ctype in (xlrd.XL_CELL_EMPTY, xlrd.XL_CELL_BLANK, xlrd.XL_CELL_ERROR):
                    row.append("")
                else:
                    row.append(to_text(cell.value))
            rows.append(row)
        if any(any(c.strip() for c in r) for r in rows):
            table = _frame_from_rows(rows, "xls", "worksheet")
            if book.nsheets > 1:
                table.warnings.append(f"Only the first sheet with data ('{sheet.name}') was read.")
            return table
    raise EmptyFile("The workbook has no data.")


_JSON_WRAPPER_KEYS = ("expenses", "data", "records", "transactions", "items", "rows", "results")


def _records_from_json(data: object) -> list[dict]:
    if isinstance(data, list):
        if data and not all(isinstance(r, dict) for r in data):
            raise ParseError('JSON must be a list of objects, e.g. [{"date": ..., "amount": ...}].')
        return data
    if isinstance(data, dict):
        for key in _JSON_WRAPPER_KEYS:
            if key in data and isinstance(data[key], list):
                return _records_from_json(data[key])
        # column-oriented: {"date": [...], "amount": [...]}
        if data and all(isinstance(v, list) for v in data.values()):
            length = max(len(v) for v in data.values())
            return [
                {k: (v[i] if i < len(v) else None) for k, v in data.items()} for i in range(length)
            ]
    raise ParseError(
        "Unrecognised JSON structure. Use a list of objects or an object with an 'expenses' list."
    )


def parse_json(content: bytes) -> ParsedTable:
    import json

    text = _decode(content)
    if not text.strip():
        raise EmptyFile("The JSON file is empty.")
    try:
        data = json.loads(text)
    except json.JSONDecodeError:
        # Fall back to JSON Lines (one object per line).
        try:
            data = [json.loads(line) for line in text.splitlines() if line.strip()]
        except json.JSONDecodeError as exc:
            raise ParseError(
                f"The file is not valid JSON (line {exc.lineno}, column {exc.colno})."
            ) from exc
    records = _records_from_json(data)
    if not records:
        raise EmptyFile("The JSON file contains no records.")
    columns: list[str] = []
    for rec in records:
        for key in rec:
            if key not in columns:
                columns.append(key)
    rows = [
        [
            json.dumps(rec[c]) if isinstance(rec.get(c), (dict, list)) else to_text(rec.get(c))
            for c in columns
        ]
        for rec in records
    ]
    return ParsedTable(
        df=pd.DataFrame(rows, columns=[str(c).strip() for c in columns], dtype=str), fmt="json"
    )


SUPPORTED_EXTENSIONS = {"csv": parse_csv, "xlsx": parse_xlsx, "xls": parse_xls, "json": parse_json}


def parse_file(filename: str | None, content: bytes, max_bytes: int) -> ParsedTable:
    """Dispatch on the file extension. Only csv, xlsx, xls and json are accepted."""
    from app.errors import FileTooLarge, UnsupportedFileType

    name = (filename or "").strip()
    ext = name.rsplit(".", 1)[-1].lower() if "." in name else ""
    if ext not in SUPPORTED_EXTENSIONS:
        raise UnsupportedFileType(
            "Only CSV, Excel (.xlsx, .xls) and JSON files are supported.",
            {"filename": name, "supported": sorted(SUPPORTED_EXTENSIONS)},
        )
    if len(content) > max_bytes:
        raise FileTooLarge(
            f"The file is larger than the {max_bytes // (1024 * 1024)} MB limit.",
            {"max_bytes": max_bytes, "size": len(content)},
        )
    if not content:
        raise EmptyFile("The uploaded file is empty.")
    return SUPPORTED_EXTENSIONS[ext](content)
