import pandas as pd
import pytest

from app.services.analytics import breakdown


@pytest.fixture
def df():
    d = pd.DataFrame(
        {
            "date": pd.to_datetime(["2026-01-01"] * 5),
            "amount": [10.0, 30.0, 60.0, 100.0, 50.0],
            "category": ["Food", "Food", "Travel", "Rent", "Rent"],
            "payment_method": ["Card", "", "Card", "Bank", ""],
        }
    )
    return d


def test_category_breakdown_sorted_with_shares(df):
    b = breakdown(df, "category")
    assert b["total"] == 250.0
    assert [i["category"] for i in b["items"]] == ["Rent", "Travel", "Food"]
    rent = b["items"][0]
    assert rent == {"category": "Rent", "total": 150.0, "count": 2, "share": 0.6, "average": 75.0}
    assert sum(i["share"] for i in b["items"]) == pytest.approx(1.0, abs=1e-3)


def test_payment_method_groups_blank_as_unspecified(df):
    b = breakdown(df, "payment_method")
    by_name = {i["payment_method"]: i for i in b["items"]}
    assert set(by_name) == {"Card", "Bank", "Unspecified"}
    assert by_name["Unspecified"]["total"] == 80.0 and by_name["Unspecified"]["count"] == 2


def test_breakdown_single_group(df):
    b = breakdown(df[df["category"] == "Travel"], "category")
    assert b["items"][0]["share"] == 1.0
