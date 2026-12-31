import math

import pandas as pd
import pytest

from app.services.normalizers import (
    clean_category,
    clean_text,
    infer_dayfirst,
    parse_amount_value,
    parse_amounts,
    parse_dates,
)


# ---- amounts ----------------------------------------------------------------
@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        ("10", 10.0),
        ("250.50", 250.5),
        ("₹1,250.00", 1250.0),
        ("₹ 1,25,000", 125000.0),  # Indian digit grouping
        ("$99.99", 99.99),
        ("Rs. 500", 500.0),
        ("INR 75.5", 75.5),
        ("1,250", 1250.0),  # thousands separator
        ("12,50", 12.5),  # decimal comma
        ("1.234,56", 1234.56),  # European format
        ("1,234.56", 1234.56),
        ("(450)", -450.0),
        ("-200", -200.0),
        ("0", 0.0),
        (" 42 ", 42.0),
        (12.5, 12.5),
        (7, 7.0),
    ],
)
def test_parse_amount_valid(raw, expected):
    assert parse_amount_value(raw) == pytest.approx(expected)


@pytest.mark.parametrize("raw", [None, "", "   ", "abc", "12abc", "1.2.3", "N/A", "--5", math.nan])
def test_parse_amount_invalid_is_nan(raw):
    assert math.isnan(parse_amount_value(raw))


def test_parse_amounts_series_is_float64():
    result = parse_amounts(pd.Series(["10", None, "x", "₹5"]))
    assert result.dtype == "float64"
    assert result.iloc[0] == 10.0
    assert result.isna().tolist() == [False, True, True, False]


# ---- dates ------------------------------------------------------------------
def dates(*values, **kwargs):
    parsed, dayfirst = parse_dates(pd.Series(list(values)), **kwargs)
    return parsed, dayfirst


@pytest.mark.parametrize(
    "raw",
    [
        "2024-01-07",
        "7 Jan 2024",
        "Jan 7, 2024",
        "January 7 2024",
        "2024/01/07",
        "2024-01-07 00:00:00",
    ],
)
def test_unambiguous_formats_parse_to_same_day(raw):
    parsed, _ = dates(raw)
    assert parsed.iloc[0] == pd.Timestamp("2024-01-07")


def test_iso_dates_are_never_read_day_first():
    """Regression: dayfirst=True must not turn 2024-01-07 into 1 July 2024."""
    parsed, dayfirst = dates("2024-01-07", "2024-12-01", dayfirst=True)
    assert dayfirst is True
    assert parsed.tolist() == [pd.Timestamp("2024-01-07"), pd.Timestamp("2024-12-01")]


def test_ambiguous_date_defaults_to_day_first():
    parsed, dayfirst = dates("05/01/2024")
    assert dayfirst is True
    assert parsed.iloc[0] == pd.Timestamp("2024-01-05")


def test_dayfirst_can_be_forced_off():
    parsed, dayfirst = dates("05/01/2024", dayfirst=False)
    assert dayfirst is False
    assert parsed.iloc[0] == pd.Timestamp("2024-05-01")


def test_column_evidence_overrides_default_to_month_first():
    values = pd.Series(["01/15/2024", "02/03/2024"])  # 15 can only be a day
    assert infer_dayfirst(values) is False
    parsed, _ = parse_dates(values)
    assert parsed.tolist() == [pd.Timestamp("2024-01-15"), pd.Timestamp("2024-02-03")]


def test_column_evidence_confirms_day_first():
    assert infer_dayfirst(pd.Series(["14-01-2024", "05/01/2024"])) is True


def test_excel_serial_numbers_parse():
    parsed, _ = dates("45296", "45296.0")
    assert parsed.tolist() == [pd.Timestamp("2024-01-05")] * 2


@pytest.mark.parametrize(
    "raw", [None, "", "not a date", "31/02/2024", "99/99/9999", "1850-01-01", "3000-01-01"]
)
def test_invalid_or_implausible_dates_become_nat(raw):
    parsed, _ = dates(raw)
    assert pd.isna(parsed.iloc[0])


def test_time_component_is_dropped():
    parsed, _ = dates("2024-01-07 18:45:10")
    assert parsed.iloc[0] == pd.Timestamp("2024-01-07")


def test_parse_dates_keeps_index_and_dtype():
    series = pd.Series(["2024-01-05", "bad"], index=[10, 11])
    parsed, _ = parse_dates(series)
    assert list(parsed.index) == [10, 11]
    assert str(parsed.dtype).startswith("datetime64")


# ---- text -------------------------------------------------------------------
@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        ("  Food ", "Food"),
        ("a   b", "a b"),
        ("", None),
        ("   ", None),
        (None, None),
        (float("nan"), None),
    ],
)
def test_clean_text(raw, expected):
    assert clean_text(raw) == expected


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        ("food", "Food"),
        ("  TRANSPORT ", "Transport"),
        ("bank   transfer", "Bank Transfer"),
        (None, None),
    ],
)
def test_clean_category(raw, expected):
    assert clean_category(raw) == expected
