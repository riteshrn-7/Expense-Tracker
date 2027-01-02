import json

import pytest

from app.errors import EmptyFile, ParseError
from app.services.parser import parse_json


def dump(obj) -> bytes:
    return json.dumps(obj).encode()


def test_list_of_objects_with_native_types():
    t = parse_json(
        dump(
            [
                {"date": "2026-01-01", "amount": 12.5, "category": "Food"},
                {"date": "2026-01-02", "amount": 3, "note": None},
            ]
        )
    )
    assert t.fmt == "json"
    assert list(t.df.columns) == ["date", "amount", "category", "note"]
    assert t.df.iloc[0].tolist() == ["2026-01-01", "12.5", "Food", ""]
    assert t.df.iloc[1].tolist() == ["2026-01-02", "3", "", ""]


@pytest.mark.parametrize("key", ["expenses", "data", "transactions"])
def test_wrapped_list(key):
    t = parse_json(dump({key: [{"date": "2026-01-01", "amount": 1}]}))
    assert len(t.df) == 1


def test_column_oriented_object():
    t = parse_json(dump({"date": ["2026-01-01", "2026-01-02"], "amount": [1, 2]}))
    assert t.df["amount"].tolist() == ["1", "2"]


def test_json_lines_fallback():
    t = parse_json(b'{"date": "2026-01-01", "amount": 1}\n{"date": "2026-01-02", "amount": 2}\n')
    assert len(t.df) == 2


def test_nested_values_are_serialised():
    t = parse_json(dump([{"date": "2026-01-01", "amount": 1, "tags": ["a", "b"]}]))
    assert t.df.iloc[0]["tags"] == '["a", "b"]'


@pytest.mark.parametrize("raw", [b"", b"[]", b'{"expenses": []}'])
def test_empty_json(raw):
    with pytest.raises(EmptyFile):
        parse_json(raw)


@pytest.mark.parametrize("raw", [b"{not json", b"[1, 2, 3]", b"42", b'{"a": 1}'])
def test_bad_json(raw):
    with pytest.raises(ParseError):
        parse_json(raw)
