import pandas as pd
import pytest

from app.errors import EmptyFile, MissingColumns, TooManyRows
from app.services.parser import ParsedTable
from app.services.validator import ROW_COLUMN, validate_table


def table(columns, rows, warnings=None):
    return ParsedTable(
        df=pd.DataFrame(rows, columns=columns, dtype=str), fmt="csv", warnings=warnings or []
    )


def test_maps_headers_and_adds_missing_optional_columns():
    v = validate_table(
        table(["Transaction Date", "Cost", "Notes"], [["2026-01-01", "5", "tea"]]), 100
    )
    assert list(v.df.columns) == [
        "date",
        "amount",
        "category",
        "description",
        "payment_method",
        ROW_COLUMN,
    ]
    assert v.df.iloc[0]["description"] == "tea" and v.df.iloc[0]["category"] == ""
    assert v.column_mapping == {
        "Transaction Date": "date",
        "Cost": "amount",
        "Notes": "description",
    }
    assert any("Uncategorized" in w for w in v.warnings)


def test_row_numbers_follow_the_original_file():
    v = validate_table(table(["date", "amount"], [["a", "1"], ["b", "2"]]), 100)
    assert v.df[ROW_COLUMN].tolist() == [2, 3]


def test_ignored_columns_and_parser_warnings_are_reported():
    v = validate_table(
        table(["date", "amount", "category", "Ref"], [["a", "1", "x", "z"]], ["parser note"]), 100
    )
    assert v.warnings[0] == "parser note"
    assert "Ref" in v.warnings[1]
    assert "Ref" not in v.df.columns


def test_missing_required_columns():
    with pytest.raises(MissingColumns) as exc:
        validate_table(table(["when", "what"], [["a", "b"]]), 100)
    assert exc.value.details["missing"] == ["date", "amount"]
    assert exc.value.details["found_headers"] == ["when", "what"]


def test_no_rows_and_too_many_rows():
    with pytest.raises(EmptyFile):
        validate_table(table(["date", "amount"], []), 100)
    with pytest.raises(TooManyRows):
        validate_table(table(["date", "amount"], [["a", "1"]] * 3), 2)
