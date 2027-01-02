import io
from concurrent.futures import ThreadPoolExecutor

from pypdf import PdfReader

from app.store import MAX_REPORTS_PER_DATASET
from tests.conftest import cleaned_dataset, upload

BASE = "/api/v1/datasets"


def make(client, ds, **body):
    return client.post(f"{BASE}/{ds}/reports", json=body or None)


def pdf_text(content: bytes) -> str:
    return "\n".join(p.extract_text() for p in PdfReader(io.BytesIO(content)).pages)


def test_generate_and_download(client):
    ds = cleaned_dataset(client)
    r = make(client, ds)
    assert r.status_code == 201
    meta = r.json()
    assert meta["dataset_id"] == ds and meta["size_bytes"] > 5_000
    assert meta["filename"].startswith("expense-report-spend-") and meta["filename"].endswith(
        ".pdf"
    )
    assert meta["download_url"] == f"/api/v1/reports/{meta['report_id']}/download"

    d = client.get(meta["download_url"])
    assert d.status_code == 200 and d.headers["content-type"] == "application/pdf"
    assert d.headers["content-disposition"] == f'attachment; filename="{meta["filename"]}"'
    assert d.content.startswith(b"%PDF") and len(d.content) == meta["size_bytes"]
    text = pdf_text(d.content)
    assert "₹2,930.00" in text and "spend.csv" in text


def test_report_respects_filters_and_currency(client):
    ds = cleaned_dataset(client)
    meta = make(
        client, ds, categories=["Food"], start_date="2026-02-01", currency_code="usd"
    ).json()
    text = pdf_text(client.get(meta["download_url"]).content)
    assert "$80.00" in text and "categories: Food" in text and "₹" not in text
    assert make(client, ds, currency_code="chf").status_code == 201


def test_report_errors(client):
    raw = upload(client).json()["dataset_id"]
    r = make(client, raw)
    assert r.status_code == 409 and r.json()["error"]["code"] == "DATASET_NOT_CLEANED"
    assert make(client, "missing").json()["error"]["code"] == "DATASET_NOT_FOUND"
    ds = cleaned_dataset(client)
    r = make(client, ds, categories=["Nope"])
    assert r.status_code == 404 and r.json()["error"]["code"] == "NO_DATA_IN_RANGE"
    r = make(client, ds, start_date="2026-03-01", end_date="2026-01-01")
    assert r.json()["error"]["code"] == "INVALID_FILTER"
    assert make(client, ds, currency_code="rupees").json()["error"]["code"] == "VALIDATION_ERROR"


def test_unknown_report_and_reports_expire_with_the_dataset(client):
    r = client.get("/api/v1/reports/nope/download")
    assert r.status_code == 404 and r.json()["error"]["code"] == "REPORT_NOT_FOUND"
    ds = cleaned_dataset(client)
    url = make(client, ds).json()["download_url"]
    client.delete(f"{BASE}/{ds}")
    assert client.get(url).status_code == 404


def test_only_recent_reports_are_kept(client):
    ds = cleaned_dataset(client)
    urls = [make(client, ds).json()["download_url"] for _ in range(MAX_REPORTS_PER_DATASET + 1)]
    assert client.get(urls[0]).status_code == 404
    assert client.get(urls[-1]).status_code == 200


def test_concurrent_reports_do_not_clash(client):
    ds = cleaned_dataset(client)
    with ThreadPoolExecutor(4) as pool:
        codes = list(pool.map(lambda _: make(client, ds).status_code, range(4)))
    assert codes == [201] * 4
