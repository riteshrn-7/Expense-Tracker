"""Upload every fixture file through the real HTTP layer."""

import pytest
from fastapi.testclient import TestClient

from app.core.config import Settings, get_settings
from app.main import create_app

URL = "/api/v1/datasets"
BASIC_COLUMNS = ["date", "amount", "category", "description", "payment_method"]


def post(client, name, content):
    return client.post(URL, files={"file": (name, content, "application/octet-stream")})


@pytest.mark.parametrize(
    ("fixture", "fmt", "columns"),
    [
        ("basic.csv", "csv", BASIC_COLUMNS),
        ("semicolon.csv", "csv", BASIC_COLUMNS),
        ("bom_utf8.csv", "csv", BASIC_COLUMNS),
        ("flat.json", "json", BASIC_COLUMNS),
        ("wrapped.json", "json", BASIC_COLUMNS),
        ("nested.json", "json", [*BASIC_COLUMNS, "meta.source"]),
        ("basic.xlsx", "xlsx", BASIC_COLUMNS),
        ("legacy.xls", "xls", BASIC_COLUMNS),
    ],
)
def test_valid_fixtures_are_accepted(client, fixture_bytes, fixture, fmt, columns):
    r = post(client, fixture, fixture_bytes(fixture))
    assert r.status_code == 201, r.text
    body = r.json()
    assert body["format"] == fmt
    assert body["row_count"] == 3
    assert sorted(body["columns"]) == sorted(columns)


@pytest.mark.parametrize(
    ("fixture", "status", "code"),
    [
        ("empty.csv", 422, "EMPTY_FILE"),
        ("headers_only.csv", 422, "EMPTY_FILE"),
        ("invalid.json", 422, "UNREADABLE_FILE"),
        ("fake.xlsx", 422, "UNREADABLE_FILE"),
        ("corrupt.xlsx", 422, "UNREADABLE_FILE"),
        ("notes.txt", 415, "UNSUPPORTED_FILE_TYPE"),
    ],
)
def test_invalid_fixtures_are_rejected_with_clear_errors(
    client, fixture_bytes, fixture, status, code
):
    r = post(client, fixture, fixture_bytes(fixture))
    assert r.status_code == status
    error = r.json()["error"]
    assert error["code"] == code
    assert error["message"]


def test_values_stay_as_text_after_upload(client, fixture_bytes):
    dataset_id = post(client, "basic.csv", fixture_bytes("basic.csv")).json()["dataset_id"]
    rows = client.get(f"{URL}/{dataset_id}/preview").json()["rows"]
    assert rows[0] == {
        "date": "2024-01-05",
        "amount": "250.50",
        "category": "Food",
        "description": "Lunch",
        "payment_method": "UPI",
    }


def test_client_supplied_path_is_stripped_from_filename(client, fixture_bytes):
    r = post(client, "../../etc/evil.csv", fixture_bytes("basic.csv"))
    assert r.status_code == 201
    assert r.json()["filename"] == "evil.csv"


def test_each_upload_gets_its_own_dataset(client, fixture_bytes):
    a = post(client, "basic.csv", fixture_bytes("basic.csv")).json()["dataset_id"]
    b = post(client, "basic.csv", fixture_bytes("basic.csv")).json()["dataset_id"]
    assert a != b


def test_datasets_survive_application_restart(settings, fixture_bytes):
    def make_client() -> TestClient:
        app = create_app(settings)
        app.dependency_overrides[get_settings] = lambda: settings
        return TestClient(app)

    dataset_id = post(make_client(), "basic.csv", fixture_bytes("basic.csv")).json()["dataset_id"]
    r = make_client().get(f"{URL}/{dataset_id}")  # brand-new app instance, same data dir
    assert r.status_code == 200
    assert r.json()["row_count"] == 3


def test_demo_samples_upload_cleanly(client):
    from tests.conftest import SAMPLES_DIR

    for name, rows in [
        ("expenses_clean.csv", 120),
        ("expenses_clean.json", 120),
        ("expenses_clean.xlsx", 120),
        ("expenses_messy.csv", 14),
        ("expenses_messy.xlsx", 14),
    ]:
        r = post(client, name, (SAMPLES_DIR / name).read_bytes())
        assert r.status_code == 201, (name, r.text)
        assert r.json()["row_count"] == rows, name


def test_settings_object_is_not_shared_between_tests(settings):
    assert isinstance(settings, Settings)
    assert settings.max_upload_mb == 1
