"""Whole-pipeline checks: upload -> clean -> analytics -> PDF, across every file format."""

import io
import json
from pathlib import Path

import pytest
from pypdf import PdfReader

from tests.helpers import make_xls, make_xlsx

BASE = "/api/v1/datasets"
SAMPLES = Path(__file__).resolve().parents[2] / "docs" / "samples"

HEADER = ["Date", "Amount", "Category", "Description", "Payment Method"]
ROWS = [
    ["2026-01-05", 100, "Food", "Lunch", "Card"],
    ["2026-01-20", 1200, "Rent", "January rent", "Bank Transfer"],
    ["2026-02-03", 300, "Travel", "Taxi", "UPI"],
    ["2026-02-14", 80, "Food", "Cafe", "Cash"],
]
EXPECTED_TOTAL = 1680.0


def as_csv() -> bytes:
    lines = [",".join(HEADER)] + [",".join(str(c) for c in r) for r in ROWS]
    return "\n".join(lines).encode()


def as_json() -> bytes:
    return json.dumps({"expenses": [dict(zip(HEADER, r, strict=True)) for r in ROWS]}).encode()


FORMATS = {
    "csv": ("e2e.csv", as_csv),
    "json": ("e2e.json", as_json),
    "xlsx": ("e2e.xlsx", lambda: make_xlsx([HEADER, *ROWS])),
    "xls": ("e2e.xls", lambda: make_xls([HEADER, *ROWS])),
}


def pipeline(client, name: str, content: bytes) -> dict:
    """Run the full flow through HTTP and return what each stage produced."""
    up = client.post(BASE, files={"file": (name, content)})
    assert up.status_code == 201, up.text
    ds = up.json()["dataset_id"]
    assert client.get(f"{BASE}/{ds}/preview", params={"source": "cleaned"}).status_code == 409

    clean = client.post(f"{BASE}/{ds}/clean")
    assert clean.status_code == 200, clean.text
    dash = client.get(f"{BASE}/{ds}/analytics/dashboard")
    assert dash.status_code == 200, dash.text
    report = client.post(f"{BASE}/{ds}/reports")
    assert report.status_code == 201, report.text
    pdf = client.get(report.json()["download_url"])
    assert pdf.status_code == 200
    return {"upload": up.json(), "clean": clean.json(), "dash": dash.json(), "pdf": pdf.content}


@pytest.mark.parametrize("fmt", FORMATS)
def test_every_format_gives_the_same_analytics(client, fmt):
    name, build = FORMATS[fmt]
    out = pipeline(client, name, build())
    dash = out["dash"]
    assert out["upload"]["format"] == fmt
    assert out["clean"]["rows_before"] == out["clean"]["rows_after"] == 4
    assert dash["summary"]["total"] == EXPECTED_TOTAL and dash["summary"]["count"] == 4
    assert [i["category"] for i in dash["by_category"]["items"]] == ["Rent", "Travel", "Food"]
    assert [p["period"] for p in dash["by_month"]["points"]] == ["2026-01", "2026-02"]
    assert {i["payment_method"] for i in dash["by_payment_method"]["items"]} == {
        "Card", "Bank Transfer", "UPI", "Cash",
    }  # fmt: skip
    reader = PdfReader(io.BytesIO(out["pdf"]))
    text = "\n".join(p.extract_text() for p in reader.pages)
    assert out["pdf"].startswith(b"%PDF") and "₹1,680.00" in text and "UPI" in text


@pytest.mark.parametrize(
    "name",
    [
        "expenses_clean.csv",
        "expenses_clean.json",
        "expenses_clean.xlsx",
        "expenses_messy.csv",
        "expenses_messy.xlsx",
    ],
)
def test_demo_samples_run_the_whole_pipeline_consistently(client, name):
    out = pipeline(client, name, (SAMPLES / name).read_bytes())
    dash, rep = out["dash"], out["clean"]
    total = dash["summary"]["total"]

    assert dash["summary"]["count"] == rep["rows_after"] > 0
    assert rep["rows_after"] + sum(rep["dropped"].values()) == rep["rows_before"]
    assert sum(i["total"] for i in dash["by_category"]["items"]) == pytest.approx(total, abs=0.02)
    assert sum(p["total"] for p in dash["by_month"]["points"]) == pytest.approx(total, abs=0.02)
    assert sum(p["total"] for p in dash["trend"]["points"]) == pytest.approx(total, abs=0.02)
    stacked = sum(sum(s["totals"]) for s in dash["by_month"]["series"])
    assert stacked == pytest.approx(total, abs=0.02)
    assert len(PdfReader(io.BytesIO(out["pdf"])).pages) >= 2


def test_the_same_data_gives_the_same_totals_in_csv_json_and_xlsx(client):
    totals = {
        name: pipeline(client, name, (SAMPLES / name).read_bytes())["dash"]["summary"]["total"]
        for name in ("expenses_clean.csv", "expenses_clean.json", "expenses_clean.xlsx")
    }
    assert len(set(totals.values())) == 1, totals


def test_messy_sample_reports_exactly_what_was_dropped(client):
    rep = pipeline(client, "expenses_messy.csv", (SAMPLES / "expenses_messy.csv").read_bytes())[
        "clean"
    ]
    assert rep["rows_before"] == 14 and rep["rows_after"] == 6
    assert rep["dropped"]["duplicate"] == 1 and rep["dropped"]["missing_category"] == 1
    assert rep["dropped"]["non_positive_amount"] == 3
    assert {d["reason"] for d in rep["dropped_rows"]} == {k for k, n in rep["dropped"].items() if n}
