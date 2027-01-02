# Frontend

Plain HTML, CSS and JavaScript dashboard (no build step). Chart.js is loaded from a CDN.

## Run

The backend serves this folder, so one process gives you the UI and the API:

```bash
cd backend && uvicorn app.main:app --reload --port 8000
```

Open http://localhost:8000. To work on the frontend with a separate static server
instead (`python -m http.server 5173` in this folder), keep the backend running on
port 8000; the page then calls it at `http://localhost:8000` (CORS allows port 5173; other static-server ports need `window.API_BASE`).
Set `window.API_BASE` before `app.js` loads to point at another backend.

## How it talks to the backend

1. Upload: `POST /api/v1/datasets` with `auto_clean=true` (validate + clean in one call).
2. Load every cleaned row from `GET /api/v1/datasets/{id}/expenses` (paged, 1000 per page).
3. Charts, calendar, filters and the ledger are computed in the browser from those rows.
4. "Download PDF report" posts the current date range and category filter to
   `POST /api/v1/datasets/{id}/reports`, then downloads `download_url`.

The cleaning summary shown under the drop zone comes from the upload response
(`cleaned_row_count`, `row_count`, `cleaning.dropped`). The demo data shown before the
first upload is `sample.json` and has no dataset, so the PDF button stays disabled.

The sign-in is a browser-only demo (see `auth.js`); it does not protect the backend.

## Browser test

`backend/tests/e2e/test_ui_smoke.py` drives this page in Chromium (opt-in, see its docstring).
