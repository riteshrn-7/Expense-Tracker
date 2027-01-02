"""Upload the team's fixture files and demo samples through the real HTTP layer."""

from pathlib import Path

import pytest

FIXTURES = Path(__file__).parent / "fixtures"
SAMPLES = Path(__file__).resolve().parents[2] / "docs" / "samples"
BASE = "/api/v1/datasets"
COLUMNS = ["date", "amount", "category", "description", "payment_method"]


def post(client, directory, name, **data):
    content = (directory / name).read_bytes()
    return client.post(BASE, files={"file": (name, content)}, data=data)


@pytest.mark.parametrize(
    ("name", "fmt"),
    [
        ("basic.csv", "csv"),
        ("semicolon.csv", "csv"),
        ("bom_utf8.csv", "csv"),
        ("flat.json", "json"),
        ("wrapped.json", "json"),
        ("nested.json", "json"),
        ("basic.xlsx", "xlsx"),
        ("legacy.xls", "xls"),
    ],
)
def test_valid_fixtures_are_accepted(client, name, fmt):
    r = post(client, FIXTURES, name)
    assert r.status_code == 201, r.text
    body = r.json()
    assert body["format"] == fmt and body["row_count"] == 3
    assert body["columns"] == COLUMNS


@pytest.mark.parametrize(
    ("name", "status", "code"),
    [
        ("empty.csv", 422, "EMPTY_FILE"),
        ("headers_only.csv", 422, "EMPTY_FILE"),
        ("invalid.json", 422, "UNREADABLE_FILE"),
        ("fake.xlsx", 422, "UNREADABLE_FILE"),
        ("corrupt.xlsx", 422, "UNREADABLE_FILE"),
        ("notes.txt", 415, "UNSUPPORTED_FILE_TYPE"),
    ],
)
def test_invalid_fixtures_are_rejected_with_clear_errors(client, name, status, code):
    r = post(client, FIXTURES, name)
    assert r.status_code == status
    error = r.json()["error"]
    assert error["code"] == code and error["message"]


def test_raw_values_stay_as_text(client):
    ds = post(client, FIXTURES, "basic.csv").json()["dataset_id"]
    rows = client.get(f"{BASE}/{ds}/preview").json()["rows"]
    assert rows[0] == {
        "date": "2024-01-05",
        "amount": "250.50",
        "category": "Food",
        "description": "Lunch",
        "payment_method": "UPI",
    }


@pytest.mark.parametrize(
    ("name", "rows"),
    [
        ("expenses_clean.csv", 120),
        ("expenses_clean.json", 120),
        ("expenses_clean.xlsx", 120),
        ("expenses_messy.csv", 14),
        ("expenses_messy.xlsx", 14),
    ],
)
def test_demo_samples_upload(client, name, rows):
    r = post(client, SAMPLES, name)
    assert r.status_code == 201, (name, r.text)
    assert r.json()["row_count"] == rows
