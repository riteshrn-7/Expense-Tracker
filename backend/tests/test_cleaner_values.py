import pandas as pd
import pytest

from app.services.cleaner import parse_amount, parse_date, parse_dates


@pytest.mark.parametrize(
    "raw,expected",
    [
        ("12", 12.0),
        ("12.5", 12.5),
        ("  7.25 ", 7.25),
        (".5", 0.5),
        ("$1,200.50", 1200.5),
        ("USD 99", 99.0),
        ("45.00 EUR", 45.0),
        ("Rs. 500", 500.0),
        ("₹1,00,000", 100000.0),
        ("€12,50", 12.5),
        ("1.234,56", 1234.56),
        ("1,234.56", 1234.56),
        ("1,234", 1234.0),
        ("1.234.567", 1234567.0),
        ("12 500", 12500.0),
        ("12 500,75", 12500.75),
        ("(50.00)", -50.0),
        ("-12.5", -12.5),
        ("12.5-", -12.5),
        ("+8", 8.0),
        ("0", 0.0),
    ],
)
def test_parse_amount_valid(raw, expected):
    assert parse_amount(raw) == pytest.approx(expected)


@pytest.mark.parametrize(
    "raw",
    [
        "",
        "   ",
        "abc",
        "12abc34",
        "1.2.3",
        "12-34",
        "--5",
        "1,2,3",
        "12 5",
        "1e3x",
        "$",
        "()",
        "(5",
        "N/A",
    ],
)
def test_parse_amount_invalid(raw):
    assert parse_amount(raw) is None


@pytest.mark.parametrize(
    "raw,expected",
    [
        ("2026-01-05", "2026-01-05"),
        ("2026/01/05", "2026-01-05"),
        ("Jan 5, 2026", "2026-01-05"),
        ("5 January 2026", "2026-01-05"),
        ("2026-01-05 14:30:00", "2026-01-05"),
        ("2026-01-05T14:30:00+05:30", "2026-01-05"),
        ("20260105", "2026-01-05"),
        ("46027", "2026-01-05"),
        ("01/05/2026", "2026-01-05"),
    ],
)
def test_parse_date_valid(raw, expected):
    assert parse_date(raw) == pd.Timestamp(expected)


def test_dayfirst_changes_ambiguous_dates():
    assert parse_date("03/04/2026") == pd.Timestamp("2026-03-04")
    assert parse_date("03/04/2026", dayfirst=True) == pd.Timestamp("2026-04-03")
    assert parse_date("31/12/2026", dayfirst=True) == pd.Timestamp("2026-12-31")


@pytest.mark.parametrize(
    "raw", ["", "not a date", "2026-13-45", "32/01/2026", "0001-01-01", "99999999"]
)
def test_parse_date_invalid(raw):
    assert parse_date(raw) is None


def test_parse_dates_series():
    out = parse_dates(pd.Series(["2026-01-05", "bad", "2026-01-05", ""]))
    assert out.notna().tolist() == [True, False, True, False]
    assert out.iloc[0] == pd.Timestamp("2026-01-05")


def test_iso_dates_are_never_read_day_first():
    """Regression: dayfirst=True must not turn 2024-01-07 into 7 January-as-1-July."""
    assert parse_date("2024-01-07", dayfirst=True) == pd.Timestamp("2024-01-07")
    assert parse_date("2024/01/07", dayfirst=True) == pd.Timestamp("2024-01-07")
    assert parse_date("2024-12-01 10:30:00", dayfirst=True) == pd.Timestamp("2024-12-01")
