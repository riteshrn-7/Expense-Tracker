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
