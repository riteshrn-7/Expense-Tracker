"""The committed docs/openapi.json must match the running API (catches silent contract drift)."""

import importlib.util
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


def load_exporter():
    spec = importlib.util.spec_from_file_location(
        "export_openapi", ROOT / "backend/scripts/export_openapi.py"
    )
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_openapi_file_is_up_to_date():
    exporter = load_exporter()
    committed = (ROOT / "docs" / "openapi.json").read_text(encoding="utf-8")
    assert committed == exporter.render(), (
        "docs/openapi.json is stale. Run `python backend/scripts/export_openapi.py` and have "
        "the frontend developer review the diff."
    )


def test_contract_lists_every_documented_endpoint():
    import json

    spec = json.loads((ROOT / "docs" / "openapi.json").read_text(encoding="utf-8"))
    documented = {
        ("get", "/api/v1/health"),
        ("post", "/api/v1/datasets"),
        ("get", "/api/v1/datasets"),
        ("get", "/api/v1/datasets/{dataset_id}"),
        ("delete", "/api/v1/datasets/{dataset_id}"),
        ("get", "/api/v1/datasets/{dataset_id}/preview"),
        ("post", "/api/v1/datasets/{dataset_id}/clean"),
        ("get", "/api/v1/datasets/{dataset_id}/cleaning-report"),
        ("get", "/api/v1/datasets/{dataset_id}/expenses"),
        ("get", "/api/v1/datasets/{dataset_id}/summary"),
        ("get", "/api/v1/datasets/{dataset_id}/analytics/by-category"),
        ("get", "/api/v1/datasets/{dataset_id}/analytics/by-month"),
        ("get", "/api/v1/datasets/{dataset_id}/analytics/trend"),
        ("get", "/api/v1/datasets/{dataset_id}/analytics/statistics"),
        ("post", "/api/v1/datasets/{dataset_id}/reports"),
        ("get", "/api/v1/reports/{report_id}/download"),
    }
    actual = {(m, path) for path, ops in spec["paths"].items() for m in ops}
    assert documented <= actual, documented - actual
