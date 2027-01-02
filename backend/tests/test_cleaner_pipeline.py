import pandas as pd
import pytest

from app.errors import NoValidRows
from app.services.cleaner import CleanOptions, clean_table
from app.services.validator import ROW_COLUMN

COLS = ["date", "amount", "category", "description", "payment_method"]


def raw(rows):
    df = pd.DataFrame(rows, columns=COLS, dtype=str)
    df[ROW_COLUMN] = range(2, len(df) + 2)
    return df


GOOD = [
    ["2026-01-03", "$1,200.00", "rent", " January rent ", "bank"],
    ["2026-01-01", "12.5", "FOOD", "Lunch", "Card"],
    ["2026-01-01", "12.50", "Food", "Lunch", "card"],  # duplicate after cleaning
    ["2026-01-02", "7", "", "", ""],  # missing category
    ["2026-01-02", "8", "Fuel", "", ""],
    ["", "5", "Food", "", ""],  # missing date
    ["31-31-2026", "5", "Food", "", ""],  # invalid date
    ["2026-01-04", "", "Food", "", ""],  # missing amount
    ["2026-01-04", "abc", "Food", "", ""],  # invalid amount
    ["2026-01-04", "(15)", "Food", "", ""],  # negative
    ["2026-01-04", "0", "Food", "", ""],  # zero
]


def test_full_cleaning_and_report():
    df, rep = clean_table(raw(GOOD))
    assert list(df.columns) == COLS
    assert len(df) == 3 and rep["rows_before"] == 11 and rep["rows_after"] == 3
    assert df["date"].is_monotonic_increasing
    assert df["amount"].dtype == float
    assert rep["dropped"] == {
        "missing_date": 1,
        "invalid_date": 1,
        "missing_amount": 1,
        "invalid_amount": 1,
        "missing_category": 1,
        "non_positive_amount": 2,
        "duplicate": 1,
    }
    reasons = {(d["row"], d["reason"]) for d in rep["dropped_rows"]}
    assert (
        (4, "duplicate") in reasons
        and (7, "missing_date") in reasons
        and (8, "invalid_date") in reasons
    )
    assert next(d for d in rep["dropped_rows"] if d["row"] == 8)["value"] == "31-31-2026"
    assert set(df["category"]) == {"Rent", "Food", "Fuel"}
    assert rep["date_range"] == {"start": "2026-01-01", "end": "2026-01-03"}
    assert rep["fixes"]["missing_category_filled"] == 0
    assert rep["dropped_rows_truncated"] is False


def test_keep_duplicates_option():
    df, rep = clean_table(raw(GOOD[:3]), CleanOptions(drop_duplicates=False))
    assert len(df) == 3 and rep["dropped"]["duplicate"] == 0


def test_dayfirst_option():
    df, _ = clean_table(raw([["03/04/2026", "1", "a", "", ""]]), CleanOptions(dayfirst=True))
    assert df["date"].iloc[0] == pd.Timestamp("2026-04-03")


def test_amounts_are_rounded_to_two_places():
    df, _ = clean_table(
        raw([["2026-01-01", "10.004", "a", "", ""], ["2026-01-02", "3.14159", "b", "", ""]])
    )
    assert df["amount"].tolist() == [10.0, 3.14]


def test_default_category_fills_instead_of_dropping():
    df, rep = clean_table(raw(GOOD[:4]), CleanOptions(default_category="Uncategorized"))
    assert df.loc[df["amount"] == 7, "category"].iloc[0] == "Uncategorized"
    assert rep["fixes"]["missing_category_filled"] == 1 and rep["dropped"]["missing_category"] == 0


def test_custom_default_category():
    df, _ = clean_table(
        raw([["2026-01-01", "1", "", "", ""]]), CleanOptions(default_category="Misc")
    )
    assert df["category"].iloc[0] == "Misc"


def test_nothing_usable_raises_with_details():
    with pytest.raises(NoValidRows) as exc:
        clean_table(raw([["bad", "1", "a", "", ""], ["2026-01-01", "-5", "a", "", ""]]))
    assert exc.value.details["rows_before"] == 2
    assert exc.value.details["dropped"]["invalid_date"] == 1


def test_dropped_rows_are_capped():
    rows = [["bad", "1", "a", "", ""]] * 250 + [["2026-01-01", "1", "a", "", ""]]
    _, rep = clean_table(raw(rows))
    assert rep["dropped"]["invalid_date"] == 250
    assert len(rep["dropped_rows"]) == 200 and rep["dropped_rows_truncated"] is True


def test_input_frame_is_not_mutated():
    src = raw(GOOD)
    before = src.copy()
    clean_table(src)
    pd.testing.assert_frame_equal(src, before)
