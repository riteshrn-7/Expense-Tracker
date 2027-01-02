"""Real-browser smoke test: log in, upload, check the dashboard, download the PDF.

Opt-in because it needs Playwright + Chromium:

    pip install playwright && playwright install chromium
    RUN_UI_TESTS=1 pytest tests/e2e

The dashboard loads Chart.js from a CDN. Offline, point CHARTJS_FILE at a local copy of
chart.umd.js and the test serves it in place of the CDN.
"""

import io
import os
import socket
import subprocess
import sys
import time
import urllib.request
from pathlib import Path

import pytest

pytestmark = pytest.mark.skipif(
    os.environ.get("RUN_UI_TESTS") != "1", reason="set RUN_UI_TESTS=1 to run browser tests"
)
sync_api = pytest.importorskip("playwright.sync_api")
pypdf = pytest.importorskip("pypdf")

ROOT = Path(__file__).resolve().parents[3]
SAMPLES = ROOT / "docs" / "samples"


@pytest.fixture(scope="module")
def server():
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        port = s.getsockname()[1]
    proc = subprocess.Popen(
        [
            sys.executable,
            "-m",
            "uvicorn",
            "app.main:app",
            "--port",
            str(port),
            "--log-level",
            "warning",
        ],
        cwd=ROOT / "backend",
    )
    base = f"http://127.0.0.1:{port}"
    for _ in range(50):
        try:
            urllib.request.urlopen(f"{base}/api/v1/health", timeout=1)
            break
        except OSError:
            time.sleep(0.2)
    else:
        proc.kill()
        pytest.fail("server did not start")
    yield base
    proc.terminate()
    proc.wait(timeout=10)


@pytest.fixture
def page(server):
    with sync_api.sync_playwright() as p:
        browser = p.chromium.launch()
        ctx = browser.new_context(viewport={"width": 1280, "height": 900}, accept_downloads=True)
        chartjs = os.environ.get("CHARTJS_FILE")
        if chartjs:
            body = Path(chartjs).read_bytes()
            ctx.route(
                "**/chart.umd.min.js",
                lambda r: r.fulfill(body=body, content_type="application/javascript"),
            )
            ctx.route(
                "**/fonts.googleapis.com/**", lambda r: r.fulfill(body="", content_type="text/css")
            )
        pg = ctx.new_page()
        pg.goto(server + "/login.html")
        pg.evaluate("sessionStorage.setItem('user', 'smoke@example.com')")  # demo login only
        pg.goto(server + "/index.html")
        pg.wait_for_function("document.getElementById('total').textContent.length > 0")
        yield pg
        browser.close()


def wait_status(page, prefix):
    page.wait_for_function(
        "p => document.getElementById('status').textContent.startsWith(p)", arg=prefix
    )


def test_upload_dashboard_and_pdf(page):
    assert page.locator("#report").is_disabled()  # demo data has no dataset behind it

    page.set_input_files("#file", str(SAMPLES / "expenses_messy.csv"))
    wait_status(page, "Uploaded")
    assert "Removed while cleaning" in page.locator("#status").inner_text()
    assert "6 of 14 rows kept after cleaning" in page.locator("#source").inner_text()
    assert page.locator("#report").is_enabled()

    page.set_input_files("#file", str(SAMPLES / "expenses_clean.xlsx"))
    page.wait_for_function(
        "document.getElementById('source').textContent.includes('expenses_clean')"
    )
    assert page.locator("#count").inner_text() == "120"  # more than the old 100-row preview
    assert page.locator("#total").inner_text() == "₹2,59,462"
    for chart in ("pie", "bars", "line"):
        assert page.evaluate(f"!!Chart.getChart('{chart}')")

    page.select_option("#category", "Rent")
    with page.expect_download() as download:
        page.click("#report")
    text = "\n".join(
        p.extract_text()
        for p in pypdf.PdfReader(io.BytesIO(Path(download.value.path()).read_bytes())).pages
    )
    assert "categories: Rent" in text and "₹90,000.00" in text


def test_rejected_upload_shows_the_server_message_and_keeps_the_dashboard(page):
    page.set_input_files("#file", str(SAMPLES / "expenses_clean.csv"))
    wait_status(page, "Uploaded")
    page.set_input_files("#file", {"name": "notes.txt", "mimeType": "text/plain", "buffer": b"hi"})
    page.wait_for_function("document.getElementById('status').className === 'error'")
    assert "Only CSV, Excel" in page.locator("#status").inner_text()
    assert page.locator("#count").inner_text() == "120"
