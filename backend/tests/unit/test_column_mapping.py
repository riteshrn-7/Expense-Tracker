import pandas as pd
import pytest

from app.core.exceptions import MissingRequiredColumnsError
from app.services.column_mapping import apply_mapping, map_columns, normalize_header


@pytest.mark.parametrize(
    ("raw", "expected"),
    [("Txn_Date", "txndate"), (" txn-date ", "txndate"), ("TXN DATE", "txndate"), ("₹ Amt", "amt")],
)
def test_normalize_header(raw, expected):
    assert normalize_header(raw) == expected


def test_messy_sample_headers_map_correctly():
    result = map_columns(["Txn Date", "Amt", "Type", "Notes", "Mode"])
    assert result.mapping == {
        "Txn Date": "date",
        "Amt": "amount",
        "Type": "category",
        "Notes": "description",
        "Mode": "payment_method",
    }
    assert result.is_complete
    assert result.ignored == []


@pytest.mark.parametrize(
    "variant", ["DATE", "Date ", "txn_date", "Transaction-Date", "expense date"]
)
def test_date_header_variants(variant):
    assert map_columns([variant, "amount", "category"]).mapping[variant] == "date"


def test_unknown_columns_are_ignored_not_fatal():
    result = map_columns(["date", "amount", "category", "Receipt No", "Branch"])
    assert result.ignored == ["Receipt No", "Branch"]
    assert result.is_complete


def test_first_matching_column_wins_for_duplicates():
    result = map_columns(["date", "amount", "cost", "category"])
    assert result.mapping == {"date": "date", "amount": "amount", "category": "category"}
    assert result.ignored == ["cost"]


def test_missing_required_columns_detected():
    result = map_columns(["date", "notes"])
    assert result.missing_required == ["amount", "category"]
    assert not result.is_complete


def test_apply_mapping_returns_canonical_frame_in_fixed_order():
    raw = pd.DataFrame({"Amt": ["10"], "Txn Date": ["2024-01-05"], "Type": ["Food"], "Junk": ["x"]})
    frame, detected = apply_mapping(raw)
    assert list(frame.columns) == ["date", "amount", "category", "description", "payment_method"]
    assert frame.loc[0, "amount"] == "10"
    assert frame["description"].isna().all()  # optional columns are added empty
    assert detected.ignored == ["Junk"]


def test_apply_mapping_raises_with_helpful_details():
    raw = pd.DataFrame({"when": ["2024-01-05"], "amount": ["10"]})
    with pytest.raises(MissingRequiredColumnsError) as exc:
        apply_mapping(raw)
    details = exc.value.details
    assert details["missing"] == ["date", "category"]
    assert details["found_columns"] == ["when", "amount"]
    assert "txn date" in details["accepted_names"]["date"]
