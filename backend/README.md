# Backend

FastAPI + Pandas service: upload, validation, cleaning, analytics and PDF reports.

```bash
python -m venv .venv && source .venv/bin/activate
pip install -e ".[dev]"
uvicorn app.main:app --reload      # UI at http://localhost:8000, API docs at /docs
```

```bash
ruff check . && ruff format --check .
pytest --cov=app                   # unit, API and end-to-end tests
python scripts/export_openapi.py   # refresh ../docs/openapi.json after an API change
RUN_UI_TESTS=1 pytest tests/e2e    # optional browser test (needs Playwright + Chromium)
```

Configuration is read from `EXPENSE_*` environment variables or a `.env` file
(see `.env.example`). The endpoint reference is in `../docs/api-contract.md`.
