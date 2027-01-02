import pytest

from tests.conftest import cleaned_dataset, upload

BASE = "/api/v1/datasets"


@pytest.fixture
def ds(client):
    return cleaned_dataset(client)


def get(client, ds, path, **params):
    return client.get(f"{BASE}/{ds}/{path}", params=params)


def test_summary(client, ds):
    s = get(client, ds, "summary").json()
    assert s["count"] == 6 and s["total"] == 2930.0 and s["median"] == 200.0
    assert s["mean"] == 488.33 and s["min"] == 50.0 and s["max"] == 1200.0
    assert s["days"] == 56 and s["average_per_day"] == 52.32
    assert s["highest_category"] == {"name": "Rent", "total": 2400.0}
    assert s["date_range"] == {"start": "2026-01-05", "end": "2026-03-01"}


def test_statistics_extends_summary(client, ds):
    s = get(client, ds, "analytics/statistics").json()
    assert s["total"] == 2930.0 and s["months"] == 3 and s["categories"] == 3
    assert s["active_days"] == 5 and s["average_per_month"] == 976.67
    assert s["busiest_day"] == {"date": "2026-01-20", "total": 1200.0}
    assert s["highest_month"] == {"period": "2026-01", "total": 1350.0}
    assert s["q1"] <= s["median"] <= s["q3"] <= s["p90"] <= s["max"]


def test_by_category(client, ds):
    body = get(client, ds, "analytics/by-category").json()
    assert body["total"] == 2930.0
    assert [i["category"] for i in body["items"]] == ["Rent", "Travel", "Food"]
    rent = body["items"][0]
    assert rent == {
        "category": "Rent",
        "total": 2400.0,
        "count": 2,
        "share": 0.8191,
        "average": 1200.0,
    }
    assert sum(i["share"] for i in body["items"]) == pytest.approx(1, abs=1e-3)


def test_by_payment_method_groups_blanks(client, ds):
    items = get(client, ds, "analytics/by-payment-method").json()["items"]
    assert [(i["payment_method"], i["total"]) for i in items] == [
        ("Bank", 2400.0),
        ("Card", 400.0),
        ("Unspecified", 80.0),
        ("Cash", 50.0),
    ]


def test_by_month_has_totals_and_stacked_series(client, ds):
    body = get(client, ds, "analytics/by-month").json()
    assert [(p["period"], p["total"], p["count"]) for p in body["points"]] == [
        ("2026-01", 1350.0, 3),
        ("2026-02", 380.0, 2),
        ("2026-03", 1200.0, 1),
    ]
    assert body["periods"] == ["2026-01", "2026-02", "2026-03"]
    series = {s["category"]: s["totals"] for s in body["series"]}
    assert series == {
        "Rent": [1200.0, 0.0, 1200.0],
        "Travel": [0.0, 300.0, 0.0],
        "Food": [150.0, 80.0, 0.0],
    }
    assert [s["category"] for s in body["series"]] == ["Rent", "Travel", "Food"]


def test_trend_granularities(client, ds):
    daily = get(client, ds, "analytics/trend").json()
    assert daily["granularity"] == "daily" and len(daily["points"]) == 56
    weekly = get(client, ds, "analytics/trend", granularity="weekly").json()
    assert sum(p["total"] for p in weekly["points"]) == 2930.0
    assert get(client, ds, "analytics/trend", granularity="hourly").status_code == 422


def test_top_expenses(client, ds):
    items = get(client, ds, "analytics/top-expenses", limit=2).json()["items"]
    assert [(i["date"], i["amount"]) for i in items] == [
        ("2026-01-20", 1200.0),
        ("2026-03-01", 1200.0),
    ]
    assert get(client, ds, "analytics/top-expenses", limit=0).status_code == 422


def test_dashboard_bundle(client, ds):
    d = get(client, ds, "analytics/dashboard").json()
    assert set(d) == {
        "dataset_id", "filename", "filters", "available_categories", "summary", "statistics",
        "by_category", "by_payment_method", "by_month", "trend", "top_expenses",
    }  # fmt: skip
    assert d["available_categories"] == ["Food", "Rent", "Travel"]
    assert d["summary"]["total"] == 2930.0 and d["filename"] == "spend.csv"


def test_date_and_category_filters(client, ds):
    assert get(client, ds, "summary", start_date="2026-02-01").json()["total"] == 1580.0
    assert get(client, ds, "summary", end_date="2026-01-31").json()["total"] == 1350.0
    assert get(client, ds, "summary", categories="food").json()["total"] == 230.0
    both = get(client, ds, "summary", categories=["Food", "Travel"], start_date="2026-02-01")
    assert both.json()["total"] == 380.0
    dash = get(client, ds, "analytics/dashboard", categories="Rent").json()
    assert dash["filters"]["categories"] == ["Rent"]
    assert dash["available_categories"] == ["Food", "Rent", "Travel"]  # list ignores the filter


def test_bad_filters(client, ds):
    r = get(client, ds, "summary", start_date="2026-03-01", end_date="2026-01-01")
    assert r.status_code == 422 and r.json()["error"]["code"] == "INVALID_FILTER"
    assert (
        get(client, ds, "summary", start_date="not-a-date").json()["error"]["code"]
        == "VALIDATION_ERROR"
    )
    r = get(client, ds, "summary", categories="Nonexistent")
    assert r.status_code == 404 and r.json()["error"]["code"] == "NO_DATA_IN_RANGE"


def test_expenses_paging_sorting_and_search(client, ds):
    page = get(client, ds, "expenses", page_size=2).json()
    assert page["total"] == 6 and page["pages"] == 3 and page["page"] == 1
    assert page["items"][0] == {
        "date": "2026-03-01",
        "amount": 1200.0,
        "category": "Rent",
        "description": "Mar rent",
        "payment_method": "Bank",
    }
    by_amount = get(client, ds, "expenses", sort="amount", order="asc").json()["items"]
    assert by_amount[0]["amount"] == 50.0 and by_amount[-1]["amount"] == 1200.0
    assert get(client, ds, "expenses", search="RENT").json()["total"] == 2
    assert get(client, ds, "expenses", search="cafe").json()["total"] == 1
    assert get(client, ds, "expenses", categories="Food").json()["total"] == 3
    empty = get(client, ds, "expenses", page=9).json()
    assert empty["items"] == [] and empty["total"] == 6
    assert get(client, ds, "expenses", page=0).status_code == 422


def test_expenses_with_no_match_is_an_empty_list_not_an_error(client, ds):
    body = get(client, ds, "expenses", search="zzz").json()
    assert body["total"] == 0 and body["items"] == [] and body["pages"] == 0


@pytest.mark.parametrize(
    "path",
    ["expenses", "summary", "analytics/statistics", "analytics/by-category",
     "analytics/by-payment-method", "analytics/by-month", "analytics/trend",
     "analytics/top-expenses", "analytics/dashboard"],
)  # fmt: skip
def test_endpoints_require_a_cleaned_dataset(client, path):
    raw = upload(client).json()["dataset_id"]
    r = get(client, raw, path)
    assert r.status_code == 409 and r.json()["error"]["code"] == "DATASET_NOT_CLEANED"
    assert get(client, "missing", path).status_code == 404
