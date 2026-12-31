# API contract (v1)

Base path: `/api`. All responses are JSON unless noted. Interactive docs: `/docs`.

## Errors
```json
{"error": {"code": "UNSUPPORTED_FILE_TYPE", "message": "...", "details": {}}}
```
| code                    | HTTP | meaning                                              |
|-------------------------|------|------------------------------------------------------|
| UNSUPPORTED_FILE_TYPE   | 415  | extension/content is not csv, xlsx, xls or json      |
| FILE_TOO_LARGE          | 413  | upload larger than the configured limit              |
| EMPTY_FILE              | 422  | file has no data rows                                |
| PARSE_ERROR             | 422  | file could not be read in its declared format        |
| MISSING_COLUMNS         | 422  | no `date` / `amount` column could be identified      |
| TOO_MANY_ROWS           | 422  | more rows than the configured limit                  |
| NO_VALID_ROWS           | 422  | cleaning left no usable rows                         |
| DATASET_NOT_FOUND       | 404  | unknown or expired dataset id                        |
| DATASET_NOT_CLEANED     | 409  | analytics requested before cleaning                  |
| DATASET_ALREADY_CLEANED | 409  | clean requested twice                                |
| INVALID_FILTER          | 422  | bad date range or filter value                       |
| VALIDATION_ERROR        | 422  | malformed request parameters/body                    |
| NO_DATA_IN_RANGE        | 404  | filters matched zero rows                            |
| INTERNAL_ERROR          | 500  | unexpected failure                                   |

## Endpoints

### `GET /api/health`
`200 {"status": "ok", "version": "1.0.0"}`

### `POST /api/upload`
`multipart/form-data`: `file` (required), `auto_clean` (bool, default `false`).
`201`:
```json
{
  "dataset_id": "b3f1...",
  "filename": "march.csv",
  "format": "csv",
  "status": "raw",
  "rows": 120,
  "columns": ["date", "amount", "category"],
  "column_mapping": {"Transaction Date": "date", "Cost": "amount"},
  "warnings": ["Column 'Foo' was ignored"],
  "preview": [{"date": "2026-03-01", "amount": "12.5", "category": "food"}],
  "cleaning": null
}
```
With `auto_clean=true`, `status` is `clean` and `cleaning` holds the cleaning report.

### `GET /api/datasets` / `GET /api/datasets/{id}` / `DELETE /api/datasets/{id}`
Dataset info (same fields as upload minus `preview`; `created_at` and `cleaning` included).
`GET /api/datasets` returns `{"datasets": [info, ...]}` newest first. `DELETE` returns `204`.

### `GET /api/datasets/{id}/preview?limit=50&offset=0`
`{"status": "raw|clean", "total": 120, "limit": 50, "offset": 0, "rows": [...]}` (rows are raw text before cleaning, typed values after).

### `POST /api/datasets/{id}/clean`
Body (all optional): `{"dayfirst": false, "drop_duplicates": true, "default_category": "Uncategorized"}`
`200` cleaning report:
```json
{
  "rows_before": 120, "rows_after": 112,
  "dropped": {"missing_date": 0, "invalid_date": 3, "missing_amount": 0, "invalid_amount": 2,
              "non_positive_amount": 1, "duplicate": 2},
  "dropped_rows": [{"row": 7, "reason": "invalid_date", "value": "31-31-2026"}],
  "fixes": {"categories_normalised": 14, "missing_category_filled": 5, "text_trimmed": 22},
  "date_range": {"start": "2026-01-01", "end": "2026-03-31"}
}
```
`dropped_rows` is capped at 200 entries (`dropped_rows_truncated` flag).

### Filters (calculations, analytics, report)
`start_date=YYYY-MM-DD`, `end_date=YYYY-MM-DD`, `categories=Food&categories=Rent`.

### `GET /api/datasets/{id}/calculations`
```json
{"count": 112, "total": 8421.5, "mean": 75.19, "median": 42.0, "std": 110.2,
 "min": 2.5, "max": 1200.0, "average_per_day": 93.57, "days": 90,
 "highest_category": {"name": "Rent", "total": 3600.0},
 "date_range": {"start": "2026-01-01", "end": "2026-03-31"}}
```

### `GET /api/datasets/{id}/analytics/categories`
`{"total": 8421.5, "items": [{"category": "Rent", "total": 3600.0, "count": 3, "share": 0.4275, "average": 1200.0}]}` sorted by total desc.

### `GET /api/datasets/{id}/analytics/payment-methods`
Same shape as categories with `payment_method` (missing values grouped as "Unspecified").

### `GET /api/datasets/{id}/analytics/trends?granularity=daily|weekly|monthly`
`{"granularity": "monthly", "points": [{"period": "2026-01", "total": 2800.0, "count": 40}]}`
Periods with no spending inside the range are included with zero values.

### `GET /api/datasets/{id}/analytics/top-expenses?limit=10`
`{"items": [{"date": "2026-02-01", "amount": 1200.0, "category": "Rent", "description": "..."}]}`

### `GET /api/datasets/{id}/analytics/dashboard`
One call for the dashboard: `{"calculations": {...}, "categories": {...}, "payment_methods": {...}, "monthly": {...}, "daily": {...}, "top_expenses": {...}, "filters": {...}}`.

### `GET /api/datasets/{id}/report.pdf?currency=USD`
`application/pdf`, `Content-Disposition: attachment; filename="expense-report-<name>.pdf"`.
