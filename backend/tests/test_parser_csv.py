import pytest

from app.errors import EmptyFile
from app.services.parser import parse_csv, to_text


def test_basic_csv():
    t = parse_csv(b"Date,Amount,Category\n2026-01-01,12.5,Food\n2026-01-02,3,Travel\n")
    assert t.fmt == "csv"
    assert list(t.df.columns) == ["Date", "Amount", "Category"]
    assert t.df.iloc[0].tolist() == ["2026-01-01", "12.5", "Food"]
    assert t.warnings == []


@pytest.mark.parametrize("delim", [";", "\t", "|"])
def test_delimiter_sniffing(delim):
    raw = delim.join(["date", "amount"]) + "\n" + delim.join(["2026-01-01", "5"]) + "\n"
    t = parse_csv(raw.encode())
    assert list(t.df.columns) == ["date", "amount"]
    assert t.df.iloc[0].tolist() == ["2026-01-01", "5"]


def test_bom_and_cp1252_and_utf16():
    assert list(parse_csv("\ufeffdate,amount\n2026-01-01,1\n".encode("utf-8")).df.columns) == [
        "date",
        "amount",
    ]
    t = parse_csv("date,amount,description\n2026-01-01,1,Café\n".encode("cp1252"))
    assert t.df.iloc[0]["description"] == "Café"
    t = parse_csv("date,amount\n2026-01-01,1\n".encode("utf-16"))
    assert t.df.iloc[0]["amount"] == "1"


def test_quoted_fields_and_blank_lines():
    t = parse_csv(b'date,amount,description\n\n2026-01-01,"1,200.50","Lunch, with team"\n\n')
    assert len(t.df) == 1
    assert t.df.iloc[0].tolist() == ["2026-01-01", "1,200.50", "Lunch, with team"]


def test_ragged_rows_are_padded_and_reported():
    t = parse_csv(b"date,amount,category\n2026-01-01,5\n2026-01-02,6,Food,extra\n")
    assert t.df.iloc[0].tolist() == ["2026-01-01", "5", ""]
    assert t.df.iloc[1].tolist() == ["2026-01-02", "6", "Food"]
    assert "2 row(s)" in t.warnings[0]


def test_header_only_gives_empty_frame():
    assert len(parse_csv(b"date,amount\n").df) == 0


@pytest.mark.parametrize("raw", [b"", b"   \n\n"])
def test_empty_csv_raises(raw):
    with pytest.raises(EmptyFile):
        parse_csv(raw)


def test_to_text():
    assert to_text(None) == "" and to_text(float("nan")) == ""
    assert to_text(12.0) == "12" and to_text(12.5) == "12.5" and to_text(7) == "7"
