"""PDF report endpoints: generate a report for a cleaned dataset, then download it."""

from fastapi import APIRouter, Response

from app.deps import SettingsDep, StoreDep
from app.routers.analytics import frame_for
from app.routers.datasets import cleaned
from app.schemas import ReportMetadata, ReportRequest
from app.services.filters import Filters
from app.services.pdf_report import build_report, report_filename

router = APIRouter(tags=["reports"])

CURRENCY_SYMBOLS = {"INR": "₹", "USD": "$", "EUR": "€", "GBP": "£", "JPY": "¥"}


def currency_for(request: ReportRequest, settings) -> tuple[str, str]:
    """Return (code, symbol); unknown codes are shown as 'CHF ' style prefixes."""
    if not request.currency_code:
        return settings.currency_code, settings.currency_symbol
    code = request.currency_code.upper()
    return code, CURRENCY_SYMBOLS.get(code, f"{code} ")


@router.post(
    "/datasets/{dataset_id}/reports",
    response_model=ReportMetadata,
    status_code=201,
    summary="Generate a PDF report",
)
def create_report(
    dataset_id: str,
    store: StoreDep,
    settings: SettingsDep,
    body: ReportRequest | None = None,
) -> dict:
    body = body or ReportRequest()
    filters = Filters(body.start_date, body.end_date, tuple(body.categories))
    ds = cleaned(store.get(dataset_id))
    df = frame_for(store, dataset_id, filters)
    code, symbol = currency_for(body, settings)
    pdf = build_report(
        df,
        filename=ds.filename,
        filters=filters.as_dict(),
        cleaning=ds.cleaning_report,
        warnings=ds.warnings,
        symbol=symbol,
        code=code,
    )
    report = store.add_report(ds.id, report_filename(ds.filename), pdf)
    return {
        "report_id": report.id,
        "dataset_id": ds.id,
        "filename": report.filename,
        "size_bytes": len(pdf),
        "created_at": report.created_at,
        "download_url": f"/api/v1/reports/{report.id}/download",
    }


@router.get("/reports/{report_id}/download", summary="Download a generated PDF report")
def download_report(report_id: str, store: StoreDep) -> Response:
    report = store.get_report(report_id)
    return Response(
        content=report.pdf,
        media_type="application/pdf",
        headers={"Content-Disposition": f'attachment; filename="{report.filename}"'},
    )
