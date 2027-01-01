from tests.conftest import upload
from tests.helpers import make_xls, make_xlsx


def test_upload_csv_returns_raw_dataset_with_preview(client):
    r = upload(client)
    assert r.status_code == 201
    body = r.json()
    assert body["format"] == "csv" and body["status"] == "raw" and body["rows"] == 5
    assert body["columns"] == ["date", "amount", "category", "description", "payment_method"]
    assert body["column_mapping"]["Payment Method"] == "payment_method"
    assert body["cleaning"] is None
    assert body["preview"][0] == {
        "date": "2026-01-05",
        "amount": "12.50",
        "category": "food",
        "description": "Lunch",
        "payment_method": "card",
    }
    assert len(body["dataset_id"]) == 32


def test_upload_with_auto_clean(client):
    body = upload(client, auto_clean="true").json()
    assert body["status"] == "clean" and body["rows"] == 3
    assert body["cleaning"]["dropped"]["duplicate"] == 1
    assert body["cleaning"]["dropped"]["invalid_date"] == 1
    assert body["preview"][0]["category"] == "food"  # preview shows the raw rows


def test_upload_excel_and_json(client):
    assert upload(client, "a.xlsx", make_xlsx()).json()["format"] == "xlsx"
    assert upload(client, "a.xls", make_xls()).json()["format"] == "xls"
    js = b'{"expenses": [{"date": "2026-01-01", "amount": 5, "category": "Food"}]}'
    assert upload(client, "a.json", js).json()["format"] == "json"


def test_upload_rejects_unsupported_type(client):
    r = upload(client, "notes.txt", b"hello")
    assert r.status_code == 415 and r.json()["error"]["code"] == "UNSUPPORTED_FILE_TYPE"


def test_upload_rejects_oversize(client):
    r = upload(client, "big.csv", b"date,amount\n" + b"2026-01-01,1\n" * 120_000)
    assert r.status_code == 413 and r.json()["error"]["code"] == "FILE_TOO_LARGE"


def test_upload_rejects_empty_and_missing_columns(client):
    assert upload(client, "e.csv", b"").json()["error"]["code"] == "EMPTY_FILE"
    r = upload(client, "m.csv", b"when,what\na,b\n")
    assert r.status_code == 422 and r.json()["error"]["code"] == "MISSING_COLUMNS"
    assert upload(client, "bad.xlsx", b"junk").json()["error"]["code"] == "PARSE_ERROR"


def test_upload_without_file_is_validation_error(client):
    r = client.post("/api/upload")
    assert r.status_code == 422 and r.json()["error"]["code"] == "VALIDATION_ERROR"


def test_all_rows_invalid_with_auto_clean(client):
    r = upload(client, "x.csv", b"date,amount,category\nnope,1,Food\n", auto_clean="true")
    assert r.status_code == 422 and r.json()["error"]["code"] == "NO_VALID_ROWS"
    assert client.app.state.store.list() == []
