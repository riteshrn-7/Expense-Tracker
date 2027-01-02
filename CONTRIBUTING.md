# Contributing

## Branches
`main` must always be green. Work on short-lived branches:
`feat/backend-<topic>`, `feat/frontend-<topic>`, `fix/<topic>`, `docs/<topic>`.

## Commits
Conventional Commits: `feat:`, `fix:`, `test:`, `docs:`, `chore:`, `refactor:`.
Each commit must pass the test suite and lint. One logical change per commit.

## Avoiding conflicts
- Backend dev edits `backend/` and `docs/`; frontend dev edits `frontend/`.
- Any change to `backend/app/schemas.py` or `docs/openapi.json` needs review from the other developer.
  After changing the API run `python backend/scripts/export_openapi.py` (a test fails if the file is stale).

## Backend checks
```bash
cd backend
ruff check . && ruff format --check .
pytest
```

Optional browser test of the dashboard: `RUN_UI_TESTS=1 pytest tests/e2e` (see the test's docstring).
