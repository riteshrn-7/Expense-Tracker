import io
from datetime import datetime

import pandas as pd
import pytest
import xlwt

from app.core.exceptions import EmptyFileError, UnreadableFileError
from app.schemas.dataset import FileFormat
from app.services.ingestion import parse_upload

ALLOWED = (".csv", ".xlsx", ".xls", ".json")


def parse(name, content):
    return parse_upload(name, content, allowed=ALLOWED, max_rows=1000)


def make_xlsx(frames: dict[str, pd.DataFrame]) -> bytes:
    buf = io.BytesIO()
    with pd.ExcelWriter(buf, engine="openpyxl") as writer:
        for name, frame in frames.items():
            frame.to_excel(writer, sheet_name=name, index=False)
    return buf.getvalue()


def make_xls(rows: list[list]) -> bytes:
    book = xlwt.Workbook()
    sheet = book.add_sheet("Expenses")
    for r, row in enumerate(rows):
        for c, value in enumerate(row):
            sheet.write(r, c, value)
    buf = io.BytesIO()
    book.save(buf)
    return buf.getvalue()


def test_xlsx_basic():
    frame = pd.DataFrame(
        {
            "Date": [datetime(2024, 1, 5), datetime(2024, 1, 6)],
            "Amount": [10.5, 20],
            "Cat": ["A", "B"],
        }
    )
    fmt, df = parse("e.xlsx", make_xlsx({"Sheet1": frame}))
    assert fmt == FileFormat.XLSX
    assert list(df.columns) == ["Date", "Amount", "Cat"]
    assert len(df) == 2
    assert df.loc[0, "Date"].startswith("2024-01-05")  # Excel dates survive as parseable text
    assert df.loc[0, "Amount"] == "10.5"


def test_xls_basic():
    fmt, df = parse(
        "legacy.xls", make_xls([["Date", "Amount", "Category"], ["2024-01-05", 10, "Food"]])
    )
    assert fmt == FileFormat.XLS
    assert list(df.columns) == ["Date", "Amount", "Category"]
    assert len(df) == 1
    assert df.loc[0, "Category"] == "Food"


def test_first_non_empty_sheet_is_used():
    empty = pd.DataFrame()
    data = pd.DataFrame({"Date": ["2024-01-05"], "Amount": [5]})
    _, df = parse("e.xlsx", make_xlsx({"Blank": empty, "Real": data}))
    assert list(df.columns) == ["Date", "Amount"]


def test_workbook_with_only_empty_sheets_is_empty():
    with pytest.raises(EmptyFileError):
        parse("e.xlsx", make_xlsx({"Blank": pd.DataFrame()}))


def test_xlsx_extension_with_wrong_content_rejected():
    with pytest.raises(UnreadableFileError):
        parse("fake.xlsx", b"Date,Amount\n2024-01-05,10\n")


def test_xls_extension_with_xlsx_content_rejected():
    frame = pd.DataFrame({"Date": ["2024-01-05"], "Amount": [5]})
    with pytest.raises(UnreadableFileError):
        parse("mismatch.xls", make_xlsx({"S": frame}))


def test_corrupt_xlsx_rejected():
    with pytest.raises(UnreadableFileError):
        parse("bad.xlsx", b"PK\x03\x04 this is not a real workbook")
