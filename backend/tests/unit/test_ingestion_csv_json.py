import json

import pandas as pd
import pytest

from app.core.exceptions import (
    EmptyFileError,
    FileTooLargeError,
    UnreadableFileError,
    UnsupportedFileTypeError,
)
from app.schemas.dataset import FileFormat
from app.services.ingestion import detect_format, parse_upload

ALLOWED = (".csv", ".xlsx", ".xls", ".json")


def parse(name, content, max_rows=1000):
    if isinstance(content, str):
        content = content.encode("utf-8")
    return parse_upload(name, content, allowed=ALLOWED, max_rows=max_rows)


# ---- format detection ------------------------------------------------------
@pytest.mark.parametrize(
    ("name", "expected"),
    [("a.csv", FileFormat.CSV), ("A.CSV", FileFormat.CSV), ("x.y.json", FileFormat.JSON)],
)
def test_detect_format(name, expected):
    assert detect_format(name, ALLOWED) == expected


@pytest.mark.parametrize("name", ["notes.txt", "report.pdf", "noextension", "", "evil.csv.exe"])
def test_unsupported_extensions_rejected(name):
    with pytest.raises(UnsupportedFileTypeError):
        detect_format(name, ALLOWED)


# ---- CSV --------------------------------------------------------------------
def test_basic_csv():
    fmt, df = parse("e.csv", "Date,Amount,Category\n2024-01-05,10.5,Food\n2024-01-06,20,Travel\n")
    assert fmt == FileFormat.CSV
    assert list(df.columns) == ["Date", "Amount", "Category"]
    assert df.shape == (2, 3)
    assert df.loc[0, "Amount"] == "10.5"  # kept as text; cleaning parses later


def test_semicolon_delimiter_detected():
    _, df = parse("e.csv", "Date;Amount;Category\n2024-01-05;10;Food\n")
    assert list(df.columns) == ["Date", "Amount", "Category"]


def test_utf8_bom_is_stripped_from_header():
    _, df = parse("e.csv", b"\xef\xbb\xbfDate,Amount\n2024-01-05,10\n")
    assert list(df.columns) == ["Date", "Amount"]


def test_latin1_fallback():
    _, df = parse("e.csv", "Date,Category\n2024-01-05,Caf\u00e9\n".encode("latin-1"))
    assert df.loc[0, "Category"] == "Caf\u00e9"


def test_missing_cells_become_none_and_empty_columns_dropped():
    _, df = parse("e.csv", "Date,Amount,Notes\n2024-01-05,,\n2024-01-06,5,\n")
    assert "Notes" not in df.columns
    assert pd.isna(df.loc[0, "Amount"])


def test_fully_blank_rows_are_dropped():
    _, df = parse("e.csv", "Date,Amount\n2024-01-05,10\n,\n2024-01-06,20\n")
    assert len(df) == 2


def test_whitespace_in_headers_is_trimmed():
    _, df = parse("e.csv", " Date , Amount \n2024-01-05,10\n")
    assert list(df.columns) == ["Date", "Amount"]


def test_binary_content_rejected_as_unreadable():
    with pytest.raises(UnreadableFileError):
        parse("e.csv", b"PK\x03\x04\x00\x00\x00binary")


# ---- JSON -------------------------------------------------------------------
def test_json_list_of_objects():
    data = [{"date": "2024-01-05", "amount": 10.5, "category": "Food"}]
    fmt, df = parse("e.json", json.dumps(data))
    assert fmt == FileFormat.JSON
    assert df.loc[0, "amount"] == "10.5"


@pytest.mark.parametrize("key", ["expenses", "data", "my_custom_key"])
def test_json_wrapped_list(key):
    _, df = parse("e.json", json.dumps({key: [{"a": 1}, {"a": 2}], "meta": "x"}))
    assert len(df) == 2


def test_json_nested_objects_are_flattened():
    _, df = parse("e.json", json.dumps([{"date": "2024-01-05", "meta": {"method": "UPI"}}]))
    assert "meta.method" in df.columns


@pytest.mark.parametrize("payload", ["{bad json", '"just a string"', '{"a": 1}', "[1, 2, 3]"])
def test_invalid_json_shapes_rejected(payload):
    with pytest.raises(UnreadableFileError):
        parse("e.json", payload)


# ---- shared validation ------------------------------------------------------
@pytest.mark.parametrize("content", [b"", b"   \n  "])
def test_empty_file_rejected(content):
    with pytest.raises(EmptyFileError):
        parse("e.csv", content)


def test_headers_only_csv_is_empty():
    with pytest.raises(EmptyFileError):
        parse("e.csv", "Date,Amount,Category\n")


def test_empty_json_list_is_empty():
    with pytest.raises(EmptyFileError):
        parse("e.json", "[]")


def test_row_limit_enforced():
    rows = "\n".join(f"2024-01-01,{i},Food" for i in range(11))
    with pytest.raises(FileTooLargeError) as exc:
        parse("e.csv", "Date,Amount,Category\n" + rows, max_rows=10)
    assert exc.value.details == {"rows": 11, "max_rows": 10}


def test_unsupported_extension_checked_before_content():
    with pytest.raises(UnsupportedFileTypeError):
        parse("e.txt", "Date,Amount\n1,2\n")
