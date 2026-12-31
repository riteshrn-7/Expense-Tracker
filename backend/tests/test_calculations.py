import pandas as pd
import pytest

from app.services.calculations import date_range, money, summary


def frame(rows):
    df = pd.DataFrame(rows, columns=["date", "amount", "category"])
    df["date"] = pd.to_datetime(df["date"])
    return df


ROWS = [
    ["2026-01-01", 10.0, "Food"],
    ["2026-01-01", 20.0, "Food"],
    ["2026-01-05", 100.0, "Rent"],
    ["2026-01-10", 30.0, "Travel"],
]


def test_summary_values():
    s = summary(frame(ROWS))
    assert s["count"] == 4 and s["total"] == 160.0
    assert s["mean"] == 40.0 and s["median"] == 25.0
    assert s["std"] == pytest.approx(40.82, abs=0.01)
    assert s["min"] == 10.0 and s["max"] == 100.0
    assert s["days"] == 10 and s["average_per_day"] == 16.0
    assert s["highest_category"] == {"name": "Rent", "total": 100.0}
    assert s["date_range"] == {"start": "2026-01-01", "end": "2026-01-10"}


def test_single_row_has_zero_std_and_one_day():
    s = summary(frame([["2026-03-03", 9.99, "Food"]]))
    assert s["std"] == 0.0 and s["days"] == 1 and s["average_per_day"] == 9.99


def test_category_ties_resolve_deterministically():
    s = summary(frame([["2026-01-01", 5.0, "B"], ["2026-01-01", 5.0, "A"]]))
    assert s["highest_category"]["name"] == "A"  # ties resolve alphabetically


def test_helpers():
    assert money(3.14159) == 3.14 and money(2) == 2.0
    assert date_range(frame(ROWS)) == {"start": "2026-01-01", "end": "2026-01-10"}
