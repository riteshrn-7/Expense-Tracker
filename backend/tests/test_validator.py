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
        table(["Transaction Date", "Cost", "Type", "Notes"], [["2026-01-01", "5", "Food", "tea"]]),
        100,
    )
    assert list(v.df.columns) == [
        "date",
        "amount",
        "category",
        "description",
        "payment_method",
        ROW_COLUMN,
    ]
    assert v.df.iloc[0]["description"] == "tea" and v.df.iloc[0]["payment_method"] == ""
    assert v.column_mapping == {
        "Transaction Date": "date",
        "Cost": "amount",
        "Type": "category",
        "Notes": "description",
    }


def test_row_numbers_follow_the_original_file():
    v = validate_table(
        table(["date", "amount", "category"], [["a", "1", "x"], ["b", "2", "y"]]), 100
    )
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
    assert exc.value.details["missing"] == ["date", "amount", "category"]
    assert exc.value.details["found_headers"] == ["when", "what"]


def test_category_column_is_required():
    with pytest.raises(MissingColumns) as exc:
        validate_table(table(["date", "amount"], [["a", "1"]]), 100)
    assert exc.value.details["missing"] == ["category"]


def test_no_rows_and_too_many_rows():
    with pytest.raises(EmptyFile):
        validate_table(table(["date", "amount", "category"], []), 100)
    with pytest.raises(TooManyRows):
        validate_table(table(["date", "amount", "category"], [["a", "1", "x"]] * 3), 2)
