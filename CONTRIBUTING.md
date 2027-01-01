# Contributing

## Branches
`main` must always be green. Work on short-lived branches:
`feat/backend-<topic>`, `feat/frontend-<topic>`, `fix/<topic>`, `docs/<topic>`.

## Commits
Conventional Commits: `feat:`, `fix:`, `test:`, `docs:`, `chore:`, `refactor:`.
Each commit must pass the test suite and lint. One logical change per commit.

## Avoiding conflicts
- Backend dev edits `backend/` and `docs/`; frontend dev edits `frontend/`.
- Any change to `backend/app/schemas/` or `docs/openapi.json` needs review from the other developer.

## Backend checks
```bash
cd backend
ruff check . && ruff format --check .
pytest
```
