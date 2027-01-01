from tests.conftest import upload
from tests.helpers import make_xls, make_xlsx


def test_upload_csv_returns_metadata(client):
    r = upload(client)
    assert r.status_code == 201
    body = r.json()
    assert body["format"] == "csv" and body["status"] == "uploaded" and body["row_count"] == 5
    assert body["cleaned_row_count"] is None and body["cleaning"] is None
    assert body["filename"] == "expenses.csv"
    assert body["columns"] == ["date", "amount", "category", "description", "payment_method"]
    assert body["column_mapping"]["Payment Method"] == "payment_method"
    assert len(body["dataset_id"]) == 32
    assert body["created_at"] and body["updated_at"]
    assert "preview" not in body


def test_upload_with_auto_clean(client):
    body = upload(client, auto_clean="true").json()
    assert body["status"] == "cleaned" and body["row_count"] == 5 and body["cleaned_row_count"] == 3
    assert body["cleaning"]["dropped"]["duplicate"] == 1
    assert body["cleaning"]["dropped"]["invalid_date"] == 1


def test_upload_excel_and_json(client):
    assert upload(client, "a.xlsx", make_xlsx()).json()["format"] == "xlsx"
    assert upload(client, "a.xls", make_xls()).json()["format"] == "xls"
    js = b'{"expenses": [{"date": "2026-01-01", "amount": 5, "category": "Food"}]}'
    assert upload(client, "a.json", js).json()["format"] == "json"


def test_client_supplied_path_is_stripped_from_filename(client):
    assert upload(client, "../../etc/evil.csv").json()["filename"] == "evil.csv"


def test_each_upload_gets_its_own_dataset(client):
    assert upload(client).json()["dataset_id"] != upload(client).json()["dataset_id"]


def test_upload_rejects_unsupported_type(client):
    r = upload(client, "notes.txt", b"hello")
    assert r.status_code == 415 and r.json()["error"]["code"] == "UNSUPPORTED_FILE_TYPE"


def test_upload_rejects_oversize(client):
    r = upload(client, "big.csv", b"date,amount\n" + b"2026-01-01,1\n" * 120_000)
    assert r.status_code == 413 and r.json()["error"]["code"] == "FILE_TOO_LARGE"


def test_upload_rejects_empty_and_missing_columns(client):
    assert upload(client, "e.csv", b"").json()["error"]["code"] == "EMPTY_FILE"
    r = upload(client, "m.csv", b"when,what\na,b\n")
    body = r.json()["error"]
    assert r.status_code == 422 and body["code"] == "MISSING_REQUIRED_COLUMNS"
    assert body["details"]["missing"] == ["date", "amount", "category"]
    assert upload(client, "bad.xlsx", b"junk").json()["error"]["code"] == "UNREADABLE_FILE"


def test_upload_without_file_is_validation_error(client):
    r = client.post("/api/v1/datasets")
    assert r.status_code == 422 and r.json()["error"]["code"] == "VALIDATION_ERROR"


def test_all_rows_invalid_with_auto_clean(client):
    r = upload(client, "x.csv", b"date,amount,category\nnope,1,Food\n", auto_clean="true")
    assert r.status_code == 422 and r.json()["error"]["code"] == "EMPTY_AFTER_CLEANING"
    assert client.app.state.store.list() == []


def test_cors_allows_the_frontend_dev_server(client):
    r = client.options(
        "/api/v1/datasets",
        headers={"Origin": "http://localhost:5173", "Access-Control-Request-Method": "POST"},
    )
    assert r.headers["access-control-allow-origin"] == "http://localhost:5173"
