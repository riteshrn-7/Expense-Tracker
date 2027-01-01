# Expense Tracker

Expense analytics application: upload CSV / Excel / JSON expense files, clean and
validate them, explore dashboards, and download a professional PDF report.

> **Status:** early development. See [docs/architecture.md](docs/architecture.md).

## Repository layout

| Path        | Purpose                                   | Owner            |
|-------------|-------------------------------------------|------------------|
| `backend/`  | FastAPI + Pandas service (API, cleaning, analytics, PDF) | Ritesh Nalawade |
| `frontend/` | Dashboard UI                              | samarth Rahatwal    |
| `docs/`     | Architecture, API contract, sample data   | Shared           |

## Quick start (backend)

```bash
cd backend
python -m venv .venv && source .venv/bin/activate
pip install -e ".[dev]"
cp .env.example .env            # optional; defaults work
uvicorn app.main:app --reload   # http://localhost:8000/docs
```

Try it with the demo files in `docs/samples/`:

```bash
curl -F "file=@../docs/samples/expenses_clean.csv" http://localhost:8000/api/v1/datasets
```

Run checks:

```bash
ruff check . && ruff format --check .
pytest
```

## Implementation status

| Area | Status |
|---|---|
| App scaffold, config, error envelope, CI | done |
| Upload: CSV, JSON, XLSX, XLS (`POST /datasets`, get, preview, delete) | done |
| Cleaning pipeline (`POST /datasets/{id}/clean`) | next |
| Expenses, summary and analytics endpoints | planned |
| PDF reports | planned |
| Dashboard (frontend) | frontend developer |

## Demo data
`docs/samples/` holds clean files (CSV, JSON, XLSX) and deliberately messy ones
(`expenses_messy.*`) that exercise the cleaning rules. Regenerate everything with
`python backend/scripts/generate_sample_data.py`.
