# Architecture

## Goals
Upload expense files (CSV, XLSX, XLS, JSON) -> validate and clean -> analyse -> visualise -> export PDF.

## Layers (backend)

```
HTTP request
   |
api/v1/*        thin routers: parse request, call a service, return a schema
   |
services/*      all business logic (ingestion, cleaning, calculations, analytics, reports)
   |
repositories/*  the only code that touches storage (interface + file-based implementation)
```

Rules:
- Routers never contain business logic. Services never import FastAPI.
- `schemas/` (Pydantic) is the API contract; the OpenAPI file is generated from it.
- Storage sits behind `DatasetRepository`, so the file-based store can be swapped for a database later.

## Technology
Python 3.12, FastAPI, Pydantic v2, Pandas, openpyxl (.xlsx), python-calamine (.xls),
ReportLab + Matplotlib (PDF), pytest, ruff.

## Data flow
1. `POST /datasets` stores the raw upload and returns a `dataset_id` (status `uploaded`).
2. `POST /datasets/{id}/clean` produces a cleaned dataset and a `CleaningReport` (status `cleaned`).
3. Expense, summary and analytics endpoints read the cleaned dataset only.
4. `POST /datasets/{id}/reports` renders a PDF; `GET /reports/{id}/download` streams it.

## Canonical expense schema
| Field | Required | Notes |
|---|---|---|
| date | yes | normalised to ISO `YYYY-MM-DD` |
| amount | yes | positive decimal, 2 d.p. |
| category | yes | trimmed, title-cased |
| description | no | |
| payment_method | no | |

## Limits (configurable via environment)
Max upload 10 MB, max 100,000 rows. Only `.csv`, `.xlsx`, `.xls`, `.json` are accepted.
