# API Contract (v1)

Base path: `/api/v1`. `docs/openapi.json` (generated, checked by a test) is the source of truth;
this page is the human-readable summary. Interactive docs: `/docs` on a running server.

| Method | Endpoint | Purpose |
|---|---|---|
| GET | `/health` | Liveness check |
| POST | `/datasets` | Multipart upload (`file`, optional `auto_clean=true`). Returns dataset metadata |
| GET | `/datasets` | List datasets |
| GET | `/datasets/{id}` | Dataset status and metadata |
| GET | `/datasets/{id}/preview?limit=&offset=&source=raw\|cleaned` | Rows as stored (`raw` = text as uploaded) |
| DELETE | `/datasets/{id}` | Remove a dataset and its reports |
| POST | `/datasets/{id}/clean` | Run the cleaning pipeline, returns `CleaningReport` |
| GET | `/datasets/{id}/cleaning-report` | Last cleaning report |
| GET | `/datasets/{id}/expenses` | Paginated, filterable expenses |
| GET | `/datasets/{id}/summary` | Totals and headline statistics |
| GET | `/datasets/{id}/analytics/by-category` | Pie chart data |
| GET | `/datasets/{id}/analytics/by-month` | Bar chart data (totals + stacked per-category series) |
| GET | `/datasets/{id}/analytics/trend?granularity=daily\|weekly\|monthly` | Line chart data |
| GET | `/datasets/{id}/analytics/statistics` | Detailed statistics |
| GET | `/datasets/{id}/analytics/by-payment-method` | Spend per payment method |
| GET | `/datasets/{id}/analytics/top-expenses?limit=` | Largest expenses |
| GET | `/datasets/{id}/analytics/dashboard` | All of the above in one response |
| POST | `/datasets/{id}/reports` | Generate PDF, returns `report_id` and `download_url` |
| GET | `/reports/{report_id}/download` | Stream the PDF (attachment) |

## Dataset metadata
```json
{
  "dataset_id": "b3f1...", "filename": "march.csv", "format": "csv",
  "status": "uploaded", "row_count": 120, "cleaned_row_count": null,
  "columns": ["date", "amount", "category", "description", "payment_method"],
  "column_mapping": {"Txn Date": "date", "Amt": "amount"},
  "warnings": ["Ignored column(s): Ref."],
  "created_at": "...", "updated_at": "...", "cleaning": null
}
```
`status` is `uploaded` or `cleaned`. After cleaning, `cleaned_row_count` and `cleaning`
(the `CleaningReport`) are filled in. Rules for cleaning are in `data-cleaning-rules.md`.

## CleaningReport
```json
{
  "rows_before": 14, "rows_after": 6,
  "dropped": {"missing_date": 0, "invalid_date": 1, "missing_amount": 1, "invalid_amount": 1,
              "missing_category": 1, "non_positive_amount": 3, "duplicate": 1},
  "dropped_rows": [{"row": 5, "reason": "non_positive_amount", "value": "(450)"},
                   {"row": 6, "reason": "invalid_amount", "value": "abc"}],
  "dropped_rows_truncated": false,
  "fixes": {"text_trimmed": 1, "categories_normalised": 3, "missing_category_filled": 0},
  "date_range": {"start": "2024-01-06", "end": "2024-05-01"}
}
```
(This is the real report for `docs/samples/expenses_messy.csv`.)
`POST /clean` takes an optional body: `{"dayfirst": false, "drop_duplicates": true, "default_category": null}`.

## Filters
`expenses`, `summary`, every `analytics/*` endpoint and reports accept `start_date`,
`end_date` (`YYYY-MM-DD`) and `categories` (repeat the parameter). Reports take the same
values in the JSON body, plus an optional `currency_code`. `expenses` also takes `page`,
`page_size` (max 1000), `search`, `sort=date|amount` and `order=asc|desc`.

## Error envelope
Every non-2xx response has this shape:

```json
{ "error": { "code": "UNSUPPORTED_FILE_TYPE", "message": "Human readable text", "details": {} } }
```

| Code | HTTP | When |
|---|---|---|
| UNSUPPORTED_FILE_TYPE | 415 | not csv, xlsx, xls or json |
| FILE_TOO_LARGE | 413 | over the upload limit |
| EMPTY_FILE | 422 | no data rows |
| UNREADABLE_FILE | 422 | the file is not valid for its extension |
| MISSING_REQUIRED_COLUMNS | 422 | no `date`, `amount` or `category` column found (`details.missing`) |
| TOO_MANY_ROWS | 422 | more rows than the limit |
| EMPTY_AFTER_CLEANING | 422 | cleaning removed every row (`details.dropped`) |
| DATASET_NOT_FOUND | 404 | unknown or expired dataset |
| REPORT_NOT_FOUND | 404 | unknown or expired report |
| DATASET_NOT_CLEANED | 409 | analytics, reports or `source=cleaned` before cleaning |
| DATASET_ALREADY_CLEANED | 409 | `clean` called twice |
| INVALID_FILTER | 422 | `start_date` after `end_date` |
| NO_DATA_IN_RANGE | 404 | filters match no rows |
| VALIDATION_ERROR | 422 | malformed parameters or body (`details.problems`) |
| NOT_FOUND / METHOD_NOT_ALLOWED | 404 / 405 | unknown route |
| INTERNAL_ERROR | 500 | unexpected failure |

## Change rules
- Changes to `backend/app/schemas.py` or `docs/openapi.json` need review from the other developer.
  Regenerate the file with `python backend/scripts/export_openapi.py`; a test fails if it is stale.
- Additive changes are allowed within v1. Breaking changes require a new version prefix.
