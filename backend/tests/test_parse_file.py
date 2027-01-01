import pytest

from app.errors import EmptyFile, FileTooLarge, UnsupportedFileType
from app.services.parser import parse_file
from tests.helpers import make_xls, make_xlsx

LIMIT = 1024 * 1024


@pytest.mark.parametrize(
    "name,content,fmt",
    [
        ("a.csv", b"date,amount\n2026-01-01,1\n", "csv"),
        ("A.CSV", b"date,amount\n2026-01-01,1\n", "csv"),
        ("a.json", b'[{"date": "2026-01-01", "amount": 1}]', "json"),
        ("a.xlsx", make_xlsx(), "xlsx"),
        ("a.xls", make_xls(), "xls"),
    ],
)
def test_dispatch_by_extension(name, content, fmt):
    assert parse_file(name, content, LIMIT).fmt == fmt


@pytest.mark.parametrize(
    "name", ["notes.txt", "report.pdf", "data", None, "archive.csv.zip", "x.xlsm"]
)
def test_unsupported_types(name):
    with pytest.raises(UnsupportedFileType) as exc:
        parse_file(name, b"abc", LIMIT)
    assert "csv" in exc.value.details["supported"]


def test_size_limit_and_empty():
    with pytest.raises(FileTooLarge):
        parse_file("a.csv", b"x" * 11, 10)
    with pytest.raises(EmptyFile):
        parse_file("a.csv", b"", LIMIT)
