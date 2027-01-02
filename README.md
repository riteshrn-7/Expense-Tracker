# Expense Tracker

Expense analytics application: upload CSV / Excel / JSON expense files, clean and
validate them, explore a dashboard, and download a professional PDF report.

## Repository layout

| Path        | Purpose                                   | Owner            |
|-------------|-------------------------------------------|------------------|
| `backend/`  | FastAPI + Pandas service (API, cleaning, analytics, PDF) | Ritesh Nalawade |
| `frontend/` | Dashboard UI                              | samarth Rahatwal    |
| `docs/`     | Architecture, API contract, cleaning rules, sample data | Shared           |

## Quick start

```bash
cd backend
python -m venv .venv && source .venv/bin/activate
pip install -e ".[dev]"
cp .env.example .env            # optional; defaults work
uvicorn app.main:app --reload   # UI: http://localhost:8000   API docs: http://localhost:8000/docs
```

Open http://localhost:8000, sign in (the sign-in is a browser-only demo), then drop one of
the files from `docs/samples/` onto the page. Use the filters, then **Download PDF report**
to get a PDF of what you are looking at. The dashboard loads Chart.js from a CDN, so it
needs an internet connection.

The same flow from the command line:

```bash
curl -F "file=@docs/samples/expenses_messy.csv" -F auto_clean=true http://localhost:8000/api/v1/datasets
curl http://localhost:8000/api/v1/datasets/<dataset_id>/summary
curl -X POST http://localhost:8000/api/v1/datasets/<dataset_id>/reports      # then GET its download_url
```

## What it does

- **Upload** CSV, XLSX, XLS or JSON (10 MB / 100,000 rows); headers such as `Txn Date`, `Amt`
  or `Paid By` are recognised automatically.
- **Validate and clean**: tidies text and category names, parses mixed date and amount
  formats (`₹1,00,000`, `(50.00)`, `5 Jan 2026`), drops unusable rows and duplicates, and
  reports exactly what it changed ([rules](docs/data-cleaning-rules.md)).
- **Analyse**: totals, mean / median / spread, by category, month, payment method and day,
  largest expenses, all with date-range and category filters.
- **Dashboard**: summary, pie, stacked bar and line charts, spending calendar, searchable ledger.
- **PDF report**: KPIs, charts, tables and a data-quality section, for the filtered view.

## Docs

- [Architecture](docs/architecture.md)
- [API contract](docs/api-contract.md) and generated [`docs/openapi.json`](docs/openapi.json)
- [Data cleaning rules](docs/data-cleaning-rules.md)
- [Contributing](CONTRIBUTING.md)

## Development

```bash
cd backend
ruff check . && ruff format --check .
pytest --cov=app                   # unit, API and end-to-end tests
RUN_UI_TESTS=1 pytest tests/e2e    # optional: drives the dashboard in Chromium (needs Playwright)
```

## Known limits

- Data is kept in memory: restarting the server clears uploads and reports, and datasets
  expire after 120 idle minutes.
- Only expenses are tracked: zero and negative amounts (refunds) are dropped and reported.
- The demo sign-in does not protect the API; there is no authentication yet.

## Demo data
`docs/samples/` holds clean files (CSV, JSON, XLSX) and deliberately messy ones
(`expenses_messy.*`) that exercise the cleaning rules. Regenerate everything with
`python backend/scripts/generate_sample_data.py`.
