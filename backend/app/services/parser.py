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
        rows = [r for r in csv.reader(io.StringIO(text), delimiter=delimiter) if any(c.strip() for c in r)]
    except csv.Error as exc:
        raise ParseError(f"The CSV file could not be read: {exc}") from exc
    if not rows:
        raise EmptyFile("The CSV file is empty.")

    header, body = rows[0], rows[1:]
    width = len(header)
    warnings: list[str] = []
    ragged = sum(1 for r in body if len(r) != width)
    if ragged:
        warnings.append(f"{ragged} row(s) had a different number of fields than the header and were padded or trimmed.")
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
