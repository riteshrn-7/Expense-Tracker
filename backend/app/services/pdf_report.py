"""Assemble the expense report PDF (reportlab platypus)."""

import io
import os
import threading
from datetime import date, datetime
from xml.sax.saxutils import escape

import matplotlib
from reportlab.lib import colors
from reportlab.lib.enums import TA_RIGHT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import mm
from reportlab.lib.utils import ImageReader
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.pdfgen import canvas
from reportlab.platypus import (
    BaseDocTemplate,
    Frame,
    Image,
    KeepTogether,
    PageTemplate,
    Paragraph,
    Spacer,
    Table,
    TableStyle,
)

from app.services import analytics, charts
from app.services.formatting import format_money, format_percent

GREEN, INK, MUTED, RULE, SOFT = (
    colors.HexColor(c) for c in ("#1f6b4a", "#1d2a26", "#66736e", "#dfe4e1", "#f4f6f5")
)
_BUILD_LOCK = threading.Lock()  # matplotlib's pyplot state is process-global
PAGE_W, PAGE_H = A4
MARGIN = 18 * mm
CONTENT_W = PAGE_W - 2 * MARGIN
LONG_RANGE_DAYS = 120  # beyond this the trend chart switches from daily to weekly points
TABLE_ROWS = 12
DROP_LABELS = {
    "missing_date": "Missing date",
    "invalid_date": "Unreadable date",
    "missing_amount": "Missing amount",
    "invalid_amount": "Unreadable amount",
    "missing_category": "Missing category",
    "non_positive_amount": "Zero or negative amount",
    "duplicate": "Duplicate row",
}
FIX_LABELS = {
    "text_trimmed": "Text cells tidied (spaces, placeholders)",
    "categories_normalised": "Category names standardised",
    "missing_category_filled": "Missing categories filled",
}


def _register_fonts() -> None:
    if "Report" in pdfmetrics.getRegisteredFontNames():
        return
    base = os.path.join(matplotlib.get_data_path(), "fonts", "ttf")
    files = {
        "Report": "DejaVuSans.ttf",
        "Report-Bold": "DejaVuSans-Bold.ttf",
        "Report-Italic": "DejaVuSans-Oblique.ttf",
        "Report-BoldItalic": "DejaVuSans-BoldOblique.ttf",
    }
    for name, file in files.items():
        pdfmetrics.registerFont(TTFont(name, os.path.join(base, file)))
    pdfmetrics.registerFontFamily(
        "Report",
        normal="Report",
        bold="Report-Bold",
        italic="Report-Italic",
        boldItalic="Report-BoldItalic",
    )


def _styles() -> dict[str, ParagraphStyle]:
    def style(name, **kw):
        kw.setdefault("fontName", "Report")
        kw.setdefault("textColor", INK)
        return ParagraphStyle(name, **kw)

    return {
        "title": style("title", fontName="Report-Bold", fontSize=22, leading=26),
        "sub": style("sub", fontSize=9, leading=13, textColor=MUTED),
        "h2": style(
            "h2", fontName="Report-Bold", fontSize=12.5, leading=16, spaceBefore=14, spaceAfter=6
        ),
        "body": style("body", fontSize=9, leading=13),
        "small": style("small", fontSize=8, leading=11, textColor=MUTED),
        "label": style("label", fontSize=7, leading=9, textColor=MUTED),
        "kpi": style("kpi", fontName="Report-Bold", fontSize=13, leading=17),
        "cell": style("cell", fontSize=8.5, leading=11),
        "cell_r": style("cell_r", fontSize=8.5, leading=11, alignment=TA_RIGHT),
        "cell_b": style("cell_b", fontName="Report-Bold", fontSize=8.5, leading=11),
        "cell_rb": style(
            "cell_rb", fontName="Report-Bold", fontSize=8.5, leading=11, alignment=TA_RIGHT
        ),
        "head": style("head", fontName="Report-Bold", fontSize=7.5, leading=10, textColor=MUTED),
        "head_r": style(
            "head_r",
            fontName="Report-Bold",
            fontSize=7.5,
            leading=10,
            textColor=MUTED,
            alignment=TA_RIGHT,
        ),
    }


class _NumberedCanvas(canvas.Canvas):
    """Draws 'Page x of y' in the footer (needs the total, so pages are replayed at save)."""

    footer_left = "Expense Tracker"

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self._saved: list[dict] = []

    def showPage(self):
        self._saved.append(dict(self.__dict__))
        self._startPage()

    def save(self):
        total = len(self._saved)
        for state in self._saved:
            self.__dict__.update(state)
            self.setFont("Report", 7.5)
            self.setFillColor(MUTED)
            self.setStrokeColor(RULE)
            self.line(MARGIN, 14 * mm, PAGE_W - MARGIN, 14 * mm)
            self.drawString(MARGIN, 9.5 * mm, self.footer_left)
            self.drawRightString(PAGE_W - MARGIN, 9.5 * mm, f"Page {self._pageNumber} of {total}")
            super().showPage()
        super().save()


def _day(value: str) -> str:
    return datetime.strptime(value, "%Y-%m-%d").strftime("%d %b %Y").lstrip("0")


def _table(rows, widths, styles, header_rows=1, extra=()):
    table = Table(rows, colWidths=widths, repeatRows=header_rows)
    table.setStyle(
        TableStyle(
            [
                ("LINEBELOW", (0, 0), (-1, header_rows - 1), 0.8, GREEN),
                ("LINEBELOW", (0, header_rows), (-1, -1), 0.4, RULE),
                ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                ("TOPPADDING", (0, 0), (-1, -1), 4),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
                ("LEFTPADDING", (0, 0), (-1, -1), 3),
                ("RIGHTPADDING", (0, 0), (-1, -1), 3),
                *extra,
            ]
        )
    )
    return table


def _keep_sections_together(story: list) -> list:
    """Wrap each heading with the content under it so a heading is never left alone."""
    out: list = []
    group: list = []
    for item in story:
        is_heading = isinstance(item, Paragraph) and item.style.name == "h2"
        if is_heading and group:
            out.append(KeepTogether(group))
            group = []
        (group if (group or is_heading) else out).append(item)
    if group:
        out.append(KeepTogether(group))
    return out


def _image(png: bytes, width: float) -> Image:
    w, h = ImageReader(io.BytesIO(png)).getSize()
    return Image(io.BytesIO(png), width=width, height=width * h / w)


def build_report(
    df,
    *,
    filename: str,
    filters: dict,
    cleaning: dict | None,
    warnings: list[str] | None = None,
    symbol: str = "₹",
    code: str = "INR",
    generated_at: datetime | None = None,
) -> bytes:
    """Render the PDF for the (already filtered) cleaned rows ``df`` and return its bytes."""
    with _BUILD_LOCK:
        return _build_report(
            df,
            filename=filename,
            filters=filters,
            cleaning=cleaning,
            warnings=warnings,
            symbol=symbol,
            code=code,
            generated_at=generated_at,
        )


def _build_report(
    df,
    *,
    filename: str,
    filters: dict,
    cleaning: dict | None,
    warnings: list[str] | None,
    symbol: str,
    code: str,
    generated_at: datetime | None,
) -> bytes:
    _register_fonts()
    st = _styles()
    data = analytics.dashboard_bundle(df)
    summary, stats = data["summary"], data["statistics"]
    generated_at = generated_at or datetime.now()

    def money(v: float) -> str:
        return format_money(v, symbol, code)

    def p(text, style="cell"):
        return Paragraph(escape(str(text)), st[style])

    story: list = []

    # ---- title block
    rng, days = summary["date_range"], summary["days"]
    unit = "day" if days == 1 else "days"
    story += [
        Paragraph("Expense Report", st["title"]),
        Spacer(1, 3),
        Paragraph(
            f"{escape(filename)} &nbsp;·&nbsp; generated {generated_at:%d %b %Y}".replace(
                " 0", " ", 1
            ),
            st["sub"],
        ),
        Paragraph(
            f"Period: {_day(rng['start'])} – {_day(rng['end'])} ({days} {unit})",
            st["sub"],
        ),
    ]
    applied = []
    if filters.get("start_date") or filters.get("end_date"):
        applied.append(
            f"dates {filters.get('start_date') or 'start'} to {filters.get('end_date') or 'end'}"
        )
    if filters.get("categories"):
        applied.append("categories: " + ", ".join(filters["categories"]))
    if applied:
        story.append(Paragraph("Filters applied: " + escape("; ".join(applied)), st["sub"]))
    story.append(Spacer(1, 10))

    # ---- KPI grid
    top = summary["highest_category"]
    kpis = [
        ("TOTAL SPENT", money(summary["total"])),
        ("TRANSACTIONS", f"{summary['count']:,}"),
        ("AVERAGE EXPENSE", money(summary["mean"])),
        ("MEDIAN EXPENSE", money(summary["median"])),
        ("AVERAGE PER DAY", money(summary["average_per_day"])),
        ("TOP CATEGORY", f"{top['name']}"),
        ("BUSIEST DAY", _day(stats["busiest_day"]["date"])),
        ("HIGHEST MONTH", stats["highest_month"]["period"]),
    ]
    cells = [[Paragraph(escape(k), st["label"]), Paragraph(escape(v), st["kpi"])] for k, v in kpis]
    grid = [[cells[i] for i in range(0, 4)], [cells[i] for i in range(4, 8)]]
    kpi_table = Table(grid, colWidths=[CONTENT_W / 4] * 4)
    kpi_table.setStyle(
        TableStyle(
            [
                ("BOX", (0, 0), (-1, -1), 0.6, RULE),
                ("INNERGRID", (0, 0), (-1, -1), 0.6, RULE),
                ("BACKGROUND", (0, 0), (-1, -1), SOFT),
                ("TOPPADDING", (0, 0), (-1, -1), 7),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 8),
                ("LEFTPADDING", (0, 0), (-1, -1), 8),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
            ]
        )
    )
    story.append(kpi_table)

    # ---- spending by category
    cat = data["by_category"]["items"]
    story.append(Paragraph("Where the money went", st["h2"]))
    story.append(_image(charts.category_chart(cat, symbol), CONTENT_W * 0.92))
    rows = [
        [
            p("Category", "head"),
            p("Amount", "head_r"),
            p("Share", "head_r"),
            p("Items", "head_r"),
            p("Average", "head_r"),
        ]
    ]
    shown = cat[:TABLE_ROWS]
    for i in shown:
        rows.append(
            [
                p(i["category"]),
                p(money(i["total"]), "cell_r"),
                p(format_percent(i["share"]), "cell_r"),
                p(i["count"], "cell_r"),
                p(money(i["average"]), "cell_r"),
            ]
        )
    rest = cat[TABLE_ROWS:]
    if rest:
        total_rest = sum(i["total"] for i in rest)
        rows.append(
            [
                p(f"{len(rest)} other categories"),
                p(money(total_rest), "cell_r"),
                p(format_percent(sum(i["share"] for i in rest)), "cell_r"),
                p(sum(i["count"] for i in rest), "cell_r"),
                p(""),
            ]
        )
    rows.append(
        [
            p("Total", "cell_b"),
            p(money(summary["total"]), "cell_rb"),
            p("100.0%", "cell_rb"),
            p(summary["count"], "cell_rb"),
            p(money(summary["mean"]), "cell_rb"),
        ]
    )
    story.append(Spacer(1, 6))
    story.append(
        _table(
            rows,
            [CONTENT_W * f for f in (0.32, 0.22, 0.14, 0.12, 0.20)],
            st,
            extra=[
                ("LINEABOVE", (0, -1), (-1, -1), 0.8, INK),
                ("FONTNAME", (0, -1), (-1, -1), "Report-Bold"),
            ],
        )
    )

    # ---- over time
    story.append(Paragraph("Spending over time", st["h2"]))
    monthly = data["by_month"]
    story.append(Paragraph("By month, split by category", st["small"]))
    story.append(
        _image(charts.monthly_chart(monthly["periods"], monthly["series"], symbol), CONTENT_W)
    )
    if summary["days"] > LONG_RANGE_DAYS:
        points, unit, label = analytics.trends(df, "weekly")["points"], "week", "Weekly spend"
    else:
        points, unit, label = data["trend"]["points"], "day", "Daily spend"
    story.append(Spacer(1, 6))
    story.append(
        KeepTogether(
            [
                Paragraph(label, st["small"]),
                _image(charts.trend_chart(points, symbol, unit), CONTENT_W),
            ]
        )
    )

    # ---- payment methods (skip when nothing was recorded)
    methods = data["by_payment_method"]["items"]
    if any(m["payment_method"] != "Unspecified" for m in methods):
        story.append(Paragraph("Payment methods", st["h2"]))
        rows = [
            [p("Method", "head"), p("Amount", "head_r"), p("Share", "head_r"), p("Items", "head_r")]
        ]
        rows += [
            [
                p(m["payment_method"]),
                p(money(m["total"]), "cell_r"),
                p(format_percent(m["share"]), "cell_r"),
                p(m["count"], "cell_r"),
            ]
            for m in methods
        ]
        story.append(_table(rows, [CONTENT_W * f for f in (0.40, 0.26, 0.17, 0.17)], st))

    # ---- biggest expenses
    story.append(Paragraph("Largest expenses", st["h2"]))
    rows = [
        [p("Date", "head"), p("Category", "head"), p("Description", "head"), p("Amount", "head_r")]
    ]
    for e in data["top_expenses"]["items"]:
        desc = e["description"] or "–"
        rows.append(
            [
                p(_day(e["date"])),
                p(e["category"]),
                p(desc if len(desc) <= 48 else desc[:47] + "…"),
                p(money(e["amount"]), "cell_r"),
            ]
        )
    story.append(_table(rows, [CONTENT_W * f for f in (0.18, 0.22, 0.40, 0.20)], st))

    # ---- statistics
    story.append(Paragraph("Statistics", st["h2"]))
    pairs = [
        ("Mean", stats["mean"]),
        ("Median", stats["median"]),
        ("Std. deviation", stats["std"]),
        ("Smallest", stats["min"]),
        ("25th percentile", stats["q1"]),
        ("75th percentile", stats["q3"]),
        ("90th percentile", stats["p90"]),
        ("Largest", stats["max"]),
    ]
    rows = [
        [p("Measure", "head"), p("Value", "head_r"), p("Measure", "head"), p("Value", "head_r")]
    ]
    for i in range(0, len(pairs), 2):
        (a, av), (b, bv) = pairs[i], pairs[i + 1]
        rows.append([p(a), p(money(av), "cell_r"), p(b), p(money(bv), "cell_r")])
    rows.append(
        [
            p("Active days"),
            p(stats["active_days"], "cell_r"),
            p("Average per month"),
            p(money(stats["average_per_month"]), "cell_r"),
        ]
    )
    story.append(
        _table(
            rows,
            [CONTENT_W * f for f in (0.30, 0.20, 0.30, 0.20)],
            st,
            extra=[("LEFTPADDING", (2, 0), (2, -1), 16)],
        )
    )

    # ---- data quality
    if cleaning:
        story.append(Paragraph("Data quality", st["h2"]))
        kept = f"{cleaning['rows_after']:,} of {cleaning['rows_before']:,} rows were usable."
        story.append(Paragraph(kept, st["body"]))
        lines = [(DROP_LABELS.get(k, k), n) for k, n in cleaning["dropped"].items() if n]
        lines += [(FIX_LABELS.get(k, k), n) for k, n in cleaning["fixes"].items() if n]
        if lines:
            rows = [[p("Adjustment", "head"), p("Rows", "head_r")]] + [
                [p(a), p(n, "cell_r")] for a, n in lines
            ]
            story.append(Spacer(1, 4))
            story.append(_table(rows, [CONTENT_W * 0.8, CONTENT_W * 0.2], st))
        else:
            story.append(Paragraph("No rows needed to be removed or corrected.", st["small"]))
    for w in warnings or []:
        story.append(Paragraph("Note: " + escape(w), st["small"]))

    buffer = io.BytesIO()
    story = _keep_sections_together(story)
    doc = BaseDocTemplate(
        buffer,
        pagesize=A4,
        leftMargin=MARGIN,
        rightMargin=MARGIN,
        topMargin=MARGIN,
        bottomMargin=20 * mm,
        title="Expense Report",
        author="Expense Tracker",
        subject=f"Expense report for {filename}",
    )
    frame = Frame(
        MARGIN,
        20 * mm,
        CONTENT_W,
        PAGE_H - MARGIN - 20 * mm,
        id="body",
        leftPadding=0,
        rightPadding=0,
        topPadding=0,
        bottomPadding=0,
    )
    doc.addPageTemplates([PageTemplate(id="main", frames=[frame])])
    doc.build(story, canvasmaker=_NumberedCanvas)
    return buffer.getvalue()


def report_filename(dataset_filename: str, today: date | None = None) -> str:
    stem = os.path.splitext(os.path.basename(dataset_filename))[0]
    safe = "".join(c if c.isalnum() or c in "-_" else "-" for c in stem).strip("-") or "dataset"
    return f"expense-report-{safe}-{(today or date.today()).isoformat()}.pdf"
