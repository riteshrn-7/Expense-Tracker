import pandas as pd
import pytest

from app.services.analytics import top_expenses, trends


@pytest.fixture
def df():
    return pd.DataFrame(
        {
            "date": pd.to_datetime(["2026-01-01", "2026-01-01", "2026-01-12", "2026-03-02"]),
            "amount": [10.0, 5.5, 40.0, 100.0],
            "category": ["Food", "Food", "Travel", "Rent"],
            "description": ["a", "b", "c", "d"],
            "payment_method": [""] * 4,
        }
    )


def test_monthly_includes_empty_months(df):
    t = trends(df, "monthly")
    assert t["granularity"] == "monthly"
    assert t["points"] == [
        {"period": "2026-01", "total": 55.5, "count": 3},
        {"period": "2026-02", "total": 0.0, "count": 0},
        {"period": "2026-03", "total": 100.0, "count": 1},
    ]


def test_daily_fills_every_day(df):
    pts = trends(df, "daily")["points"]
    assert len(pts) == 61  # Jan 1 .. Mar 2
    assert pts[0] == {"period": "2026-01-01", "total": 15.5, "count": 2}
    assert pts[1]["total"] == 0.0 and pts[-1]["period"] == "2026-03-02"
    assert sum(p["total"] for p in pts) == pytest.approx(155.5)


def test_weekly_is_labelled_by_monday(df):
    pts = trends(df, "weekly")["points"]
    assert pts[0] == {"period": "2025-12-29", "total": 15.5, "count": 2}  # Jan 1 2026 is a Thursday
    assert (
        pts[1]["period"] == "2026-01-05"
        and pts[2]["period"] == "2026-01-12"
        and pts[2]["total"] == 40.0
    )
    assert all(pd.Timestamp(p["period"]).weekday() == 0 for p in pts)
    assert sum(p["total"] for p in pts) == pytest.approx(155.5)


def test_invalid_granularity(df):
    with pytest.raises(ValueError):
        trends(df, "yearly")


def test_top_expenses_order_and_limit(df):
    items = top_expenses(df, 2)["items"]
    assert [i["amount"] for i in items] == [100.0, 40.0]
    assert items[0] == {
        "date": "2026-03-02",
        "amount": 100.0,
        "category": "Rent",
        "description": "d",
    }
    assert len(top_expenses(df, 50)["items"]) == 4
