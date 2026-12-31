# API Contract (v1)

Base path: `/api/v1`. The generated OpenAPI document (`docs/openapi.json`) is the source of truth;
this page is the human-readable summary.

| Method | Endpoint | Purpose |
|---|---|---|
| GET | `/health` | Liveness check |
| POST | `/datasets` | Multipart upload (`file`). Returns dataset metadata |
| GET | `/datasets/{id}` | Dataset status and metadata |
| GET | `/datasets/{id}/preview?limit=` | First N rows |
| DELETE | `/datasets/{id}` | Remove a dataset |
| POST | `/datasets/{id}/clean` | Run the cleaning pipeline, returns `CleaningReport` |
| GET | `/datasets/{id}/cleaning-report` | Last cleaning report |
| GET | `/datasets/{id}/expenses` | Paginated, filterable expenses |
| GET | `/datasets/{id}/summary` | Totals and headline statistics |
| GET | `/datasets/{id}/analytics/by-category` | Pie chart data |
| GET | `/datasets/{id}/analytics/by-month` | Bar chart data |
| GET | `/datasets/{id}/analytics/trend` | Line chart data |
| GET | `/datasets/{id}/analytics/statistics` | Detailed statistics |
| POST | `/datasets/{id}/reports` | Generate PDF, returns `report_id` |
| GET | `/reports/{report_id}/download` | Stream the PDF |

## Error envelope
Every non-2xx response has this shape:

```json
{ "error": { "code": "UNSUPPORTED_FILE_TYPE", "message": "Human readable text", "details": {} } }
```

| Code | HTTP |
|---|---|
| UNSUPPORTED_FILE_TYPE | 415 |
| FILE_TOO_LARGE | 413 |
| EMPTY_FILE | 422 |
| UNREADABLE_FILE | 422 |
| MISSING_REQUIRED_COLUMNS | 422 |
| DATASET_NOT_FOUND | 404 |
| DATASET_NOT_CLEANED | 409 |
| EMPTY_AFTER_CLEANING | 422 |
| VALIDATION_ERROR | 422 |
| INTERNAL_ERROR | 500 |

## Change rules
- Changes to `backend/app/schemas/` or `docs/openapi.json` need frontend developer review.
- Additive changes are allowed within v1. Breaking changes require a new version prefix.
