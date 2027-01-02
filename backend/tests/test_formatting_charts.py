import pytest

from app.services.charts import category_chart, monthly_chart, trend_chart
from app.services.formatting import format_compact, format_money, format_percent

PNG = b"\x89PNG\r\n\x1a\n"


@pytest.mark.parametrize(
    ("value", "code", "symbol", "expected"),
    [
        (0, "INR", "₹", "₹0.00"),
        (999.5, "INR", "₹", "₹999.50"),
        (1234.5, "INR", "₹", "₹1,234.50"),
        (123456.5, "INR", "₹", "₹1,23,456.50"),
        (12345678.9, "INR", "₹", "₹1,23,45,678.90"),
        (1234567.5, "USD", "$", "$1,234,567.50"),
        (-2500, "INR", "₹", "-₹2,500.00"),
    ],
)
def test_format_money(value, code, symbol, expected):
    assert format_money(value, symbol, code) == expected


def test_compact_and_percent():
    assert format_compact(950) == "₹950"
    assert format_compact(12500) == "₹12.5K"
    assert format_compact(2_000) == "₹2K"
    assert format_compact(2_400_000, "$") == "$2.4M"
    assert format_percent(0.8191) == "81.9%"


def categories(n):
    return [{"category": f"Cat {i}", "total": 1000.0 - i * 10} for i in range(n)]


@pytest.mark.parametrize("n", [1, 3, 8, 20])
def test_category_chart_renders_any_number_of_categories(n):
    assert category_chart(categories(n)).startswith(PNG)


def test_monthly_chart_single_and_many_months():
    one = monthly_chart(["2026-01"], [{"category": "Food", "totals": [50.0]}])
    assert one.startswith(PNG)
    periods = [f"2025-{m:02d}" for m in range(1, 13)] + [f"2026-{m:02d}" for m in range(1, 7)]
    series = [{"category": f"C{i}", "totals": [float(i + m) for m in range(18)]} for i in range(9)]
    assert monthly_chart(periods, series).startswith(PNG)


@pytest.mark.parametrize("n", [1, 2, 31, 400])
def test_trend_chart(n):
    pts = [{"period": f"p{i}", "total": float(i % 7 * 10)} for i in range(n)]
    assert trend_chart(pts).startswith(PNG)


def test_short_date_labels():
    from app.services.charts import _short_date

    assert _short_date("2026-01-05") == "05 Jan"
    assert _short_date("2026-01") == "2026-01"
    assert _short_date("2026-W03") == "2026-W03"
