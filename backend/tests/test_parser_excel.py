import pytest

from app.errors import EmptyFile, ParseError
from app.services.parser import parse_xls, parse_xlsx
from tests.helpers import make_xls, make_xlsx


def test_xlsx_values_become_text():
    t = parse_xlsx(make_xlsx())
    assert t.fmt == "xlsx"
    assert list(t.df.columns) == ["Date", "Amount", "Category", "Description", "Payment Method"]
    assert t.df.iloc[0].tolist() == ["2026-01-05", "12.5", "food", "Lunch", "card"]
    assert t.df.iloc[1]["Amount"] == "1200"
    assert t.df.iloc[2]["Date"] == "2026-01-07 09:30:00"


def test_xlsx_skips_empty_sheets_and_warns():
    t = parse_xlsx(make_xlsx(extra_empty_first=True))
    assert len(t.df) == 3
    assert "Expenses" in t.warnings[0]


def test_xlsx_empty_workbook():
    with pytest.raises(EmptyFile):
        parse_xlsx(make_xlsx(rows=[]))


def test_xlsx_garbage_is_parse_error():
    with pytest.raises(ParseError):
        parse_xlsx(b"this is not a zip")


def test_xls_values_become_text():
    t = parse_xls(make_xls())
    assert t.fmt == "xls"
    assert t.df.iloc[0].tolist() == ["2026-01-05", "12.5", "food", "Lunch", "card"]
    assert t.df.iloc[1]["Amount"] == "1200"


def test_xls_garbage_and_empty():
    with pytest.raises(ParseError):
        parse_xls(b"not an xls file")
    with pytest.raises(EmptyFile):
        parse_xls(make_xls(rows=[[]]))
