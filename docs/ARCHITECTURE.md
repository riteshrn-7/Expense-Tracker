# Architecture

## Goals
- Accept expense data only as **CSV, Excel (.xlsx/.xls) or JSON**.
- Validate and clean the data, and tell the user exactly what was changed or dropped.
- Serve calculations and analytics through a documented JSON API.
- Render a dashboard (summaries, pie, bar and line charts, statistics).
- Produce a downloadable, professional PDF report.

Backend is the priority. The API contract in `docs/API.md` is the hand-off point between
the two developers: the frontend only depends on that document, and changes to it are
agreed before they are merged.

## Layout
```
backend/app/
  main.py          app factory, middleware, router wiring, static frontend mount
  config.py        settings (env driven): upload limit, row limit, TTL, currency
  errors.py        AppError hierarchy + handlers -> uniform JSON error body
  schemas.py       pydantic request/response models (the API contract in code)
  store.py         thread-safe in-memory dataset store (TTL + capacity)
  routers/         thin HTTP layer: parse request, call a service, shape response
  services/
    schema.py      canonical columns + header alias mapping
    parser.py      bytes -> raw DataFrame (csv / xlsx / xls / json)
    validator.py   structural validation (required columns, limits, empties)
    cleaner.py     value-level cleaning + cleaning report
    calculations.py  totals, mean, median, std, extremes
    analytics.py   category / payment-method / time-series / top-N
    charts.py      matplotlib PNG rendering for the PDF
    pdf_report.py  reportlab report assembly
frontend/          static HTML/CSS/vanilla JS, served by FastAPI at "/"
backend/tests/     pytest suite (unit per service + API + end-to-end)
```

## Data flow
```
upload (multipart)
   -> parser        bytes -> DataFrame (all values kept as text where possible)
   -> validator     required columns present? rows within limits? not empty?
   -> store         dataset saved with status "raw"
clean (explicit call, or auto_clean=true on upload)
   -> cleaner       trim text, normalise categories, parse amounts + dates,
                    drop invalid rows and duplicates, build report
   -> store         dataset status "clean"
calculations / analytics / report
   -> require status "clean" (409 otherwise)
   -> optional filters: start_date, end_date, categories
   -> JSON, or PDF (charts.py + pdf_report.py)
```

## Canonical schema
| column         | required | notes                                              |
|----------------|----------|----------------------------------------------------|
| date           | yes      | parsed to a calendar date                          |
| amount         | yes      | positive number; currency symbols/commas accepted  |
| category       | yes*     | blank values become "Uncategorized"                |
| description    | no       | free text                                          |
| payment_method | no       | normalised text                                    |

Headers are matched case-insensitively against aliases (e.g. `Transaction Date`,
`Cost`, `Type`, `Notes`, `Paid By`). A file must provide at least `date` and `amount`
columns; `category` falls back to "Uncategorized" when the column is absent.

## Cleaning rules
1. Strip whitespace, collapse internal spaces, treat empty/`nan`/`null`/`n/a`/`-` as missing.
2. Categories and payment methods are title-cased so `food`, `FOOD ` and `Food` merge.
3. Amounts: remove currency symbols/codes and thousands separators, support `(12.50)` as
   negative. Zero and negative amounts are not expenses and are dropped (reported).
4. Dates: parsed with pandas; unparseable dates are dropped (reported). `dayfirst` is an
   option for `31/12/2026`-style data.
5. Exact duplicate rows (all canonical columns equal) are dropped (reported).
6. Every dropped row appears in the report with its original row number and reason.

## Error model
All errors share one body: `{"error": {"code", "message", "details"}}`. Codes are stable
strings the frontend can switch on. Unexpected exceptions are logged and returned as
`INTERNAL_ERROR` without leaking internals.

## Storage
Datasets live in an in-memory store guarded by a lock, with a capacity cap and TTL
eviction. There is no database by design: uploads are analysis sessions. The store sits
behind a small interface so a persistent backend can replace it later.

## Testing strategy
Each service has unit tests with small inline fixtures; routers are tested through
FastAPI's `TestClient`; an end-to-end test runs upload -> clean -> analytics -> PDF for
all three formats. A change is committed only when the suite passes.
