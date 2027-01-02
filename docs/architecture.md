# Architecture

## Goals
Upload expense files (CSV, XLSX, XLS, JSON) -> validate and clean -> analyse -> visualise -> export PDF.

## Layers (backend)

```
HTTP request
   |
routers/*       thin HTTP layer: parse request, call a service, return a schema
   |
services/*      all business logic; never imports FastAPI
   |
store.py        the only place datasets and reports are kept (in memory)
```

| Module | Responsibility |
|---|---|
| `routers/datasets.py` | upload, metadata, preview, delete, clean, cleaning report |
| `routers/analytics.py` | expenses list, summary, statistics, by-category/month/payment, trend, top, dashboard |
| `routers/reports.py` | generate and download PDF reports |
| `services/parser.py` | bytes -> all-text DataFrame for csv / xlsx / xls / json |
| `services/schema.py`, `validator.py` | header aliases, required columns, size limits |
| `services/cleaner.py` | value-level cleaning and the `CleaningReport` |
| `services/filters.py` | shared date-range and category filters |
| `services/calculations.py`, `analytics.py` | totals, statistics, breakdowns, time series |
| `services/charts.py`, `pdf_report.py`, `formatting.py` | matplotlib charts and the reportlab PDF |
| `schemas.py` | Pydantic request/response models (the API contract in code) |
| `errors.py` | error classes and the uniform `{"error": {...}}` body |

Rules:
- Routers never contain business logic. Services never import FastAPI.
- `schemas.py` and `docs/openapi.json` are the contract. A test fails if the committed
  OpenAPI file no longer matches the running API.
- Storage sits behind `DatasetStore`, so the in-memory store can later be swapped for a database.

## Technology
Python 3.12, FastAPI, Pydantic v2, Pandas, openpyxl (.xlsx), xlrd (.xls),
ReportLab + Matplotlib (PDF), pytest, ruff. Frontend: plain HTML/CSS/JS with Chart.js.

## Data flow
1. `POST /datasets` parses and validates the file, stores the raw rows (status `uploaded`).
   With `auto_clean=true` it also cleans them in the same request.
2. `POST /datasets/{id}/clean` produces the cleaned rows and a `CleaningReport` (status `cleaned`).
3. Expense, summary and analytics endpoints read the cleaned rows only (`409 DATASET_NOT_CLEANED` before that)
   and accept the filters `start_date`, `end_date` and `categories`.
4. `POST /datasets/{id}/reports` renders a PDF of the filtered rows; `GET /reports/{id}/download` streams it.
5. The backend also serves `frontend/` at `/`, so one process gives the UI and the API.

## Canonical expense schema
| Field | Required | Notes |
|---|---|---|
| date | yes | normalised to ISO `YYYY-MM-DD` |
| amount | yes | positive decimal, 2 d.p. |
| category | yes | trimmed, title-cased |
| description | no | |
| payment_method | no | title-cased, acronyms kept (UPI) |

## Storage and limits
Datasets and their reports live in memory: restarting the server clears them. Datasets expire
after 120 minutes without use, at most 50 are kept (least recently used goes first) and each
dataset keeps its 5 newest reports. Limits: 10 MB upload, 100,000 rows. All are configurable
through `EXPENSE_*` environment variables (see `backend/.env.example`).

## Testing
Unit tests per service, API tests through FastAPI's `TestClient`, end-to-end tests for every
file format, and an opt-in Playwright test of the real dashboard (`RUN_UI_TESTS=1`).
