import io

import pandas as pd

CSV = b"Date,Amount,Category\n2024-01-05,10.5,Food\n2024-01-06,20,Travel\n"
URL = "/api/v1/datasets"


def upload(client, name="expenses.csv", content=CSV, mime="text/csv"):
    return client.post(URL, files={"file": (name, content, mime)})


def error_code(response):
    return response.json()["error"]["code"]


def test_upload_csv_returns_metadata(client):
    r = upload(client)
    assert r.status_code == 201
    body = r.json()
    assert body["format"] == "csv"
    assert body["status"] == "uploaded"
    assert body["row_count"] == 2
    assert body["columns"] == ["Date", "Amount", "Category"]
    assert len(body["dataset_id"]) == 32


def test_upload_json(client):
    payload = b'[{"date": "2024-01-05", "amount": 10, "category": "Food"}]'
    r = upload(client, "e.json", payload, "application/json")
    assert r.status_code == 201
    assert r.json()["format"] == "json"


def test_upload_xlsx(client):
    buf = io.BytesIO()
    pd.DataFrame({"Date": ["2024-01-05"], "Amount": [10], "Category": ["Food"]}).to_excel(
        buf, index=False
    )
    r = upload(client, "e.xlsx", buf.getvalue(), "application/vnd.ms-excel")
    assert r.status_code == 201
    assert r.json()["format"] == "xlsx"


def test_unsupported_type_rejected(client):
    r = upload(client, "notes.txt", b"hello", "text/plain")
    assert r.status_code == 415
    assert error_code(r) == "UNSUPPORTED_FILE_TYPE"


def test_empty_file_rejected(client):
    r = upload(client, content=b"")
    assert r.status_code == 422
    assert error_code(r) == "EMPTY_FILE"


def test_oversized_file_rejected(client):  # settings fixture caps uploads at 1 MB
    big = b"Date,Amount,Category\n" + b"2024-01-05,1,Food\n" * 100_000
    r = upload(client, content=big)
    assert r.status_code == 413
    assert error_code(r) == "FILE_TOO_LARGE"


def test_row_limit_rejected(client):  # settings fixture caps rows at 1000
    rows = b"2024-01-05,1,Food\n" * 1001
    r = upload(client, content=b"Date,Amount,Category\n" + rows)
    assert r.status_code == 413
    assert r.json()["error"]["details"]["max_rows"] == 1000


def test_missing_file_field_is_validation_error(client):
    r = client.post(URL)
    assert r.status_code == 422
    assert error_code(r) == "VALIDATION_ERROR"


def test_get_dataset_roundtrip(client):
    created = upload(client).json()
    r = client.get(f"{URL}/{created['dataset_id']}")
    assert r.status_code == 200
    assert r.json() == created


def test_get_unknown_dataset_404(client):
    r = client.get(f"{URL}/{'a' * 32}")
    assert r.status_code == 404
    assert error_code(r) == "DATASET_NOT_FOUND"


def test_preview_raw_rows(client):
    dataset_id = upload(client).json()["dataset_id"]
    r = client.get(f"{URL}/{dataset_id}/preview", params={"limit": 1})
    assert r.status_code == 200
    body = r.json()
    assert body["total_rows"] == 2
    assert body["rows"] == [{"Date": "2024-01-05", "Amount": "10.5", "Category": "Food"}]


def test_preview_cleaned_before_cleaning_is_conflict(client):
    dataset_id = upload(client).json()["dataset_id"]
    r = client.get(f"{URL}/{dataset_id}/preview", params={"source": "cleaned"})
    assert r.status_code == 409
    assert error_code(r) == "DATASET_NOT_CLEANED"


def test_preview_limit_validated(client):
    dataset_id = upload(client).json()["dataset_id"]
    assert client.get(f"{URL}/{dataset_id}/preview", params={"limit": 0}).status_code == 422


def test_delete_dataset(client):
    dataset_id = upload(client).json()["dataset_id"]
    assert client.delete(f"{URL}/{dataset_id}").status_code == 204
    assert client.get(f"{URL}/{dataset_id}").status_code == 404
    assert client.delete(f"{URL}/{dataset_id}").status_code == 404
