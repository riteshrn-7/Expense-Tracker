import io
from datetime import date, datetime

from pypdf import PdfReader

from app.services.cleaner import CleanOptions, clean_table
from app.services.parser import parse_file
from app.services.pdf_report import build_report, report_filename
from app.services.validator import validate_table
from tests.conftest import ANALYTICS_CSV

NOW = datetime(2026, 4, 2, 10, 0)


def frame(content: bytes = ANALYTICS_CSV, **options):
    validated = validate_table(parse_file("x.csv", content, 10**7), 10**6)
    return clean_table(validated.df, CleanOptions(**options))


def render(content: bytes = ANALYTICS_CSV, **kwargs):
    df, report = frame(content)
    kwargs.setdefault("filename", "march.csv")
    kwargs.setdefault("filters", {})
    kwargs.setdefault("cleaning", report)
    pdf = build_report(df, generated_at=NOW, **kwargs)
    reader = PdfReader(io.BytesIO(pdf))
    text = "\n".join(page.extract_text() for page in reader.pages)
    return pdf, reader, text


def test_report_is_a_valid_pdf_with_the_key_figures():
    pdf, reader, text = render()
    assert pdf.startswith(b"%PDF") and len(reader.pages) >= 1
    assert reader.metadata.title == "Expense Report"
    for expected in (
        "Expense Report",
        "march.csv",
        "generated 2 Apr 2026",
        "5 Jan 2026 – 1 Mar 2026 (56 days)",
        "₹2,930.00",  # total
        "Where the money went",
        "Rent",
        "Travel",
        "Payment methods",
        "Largest expenses",
        "Statistics",
        "Data quality",
    ):
        assert expected in text, expected


def test_every_page_has_a_numbered_footer():
    _, reader, text = render()
    total = len(reader.pages)
    assert f"Page 1 of {total}" in text and f"Page {total} of {total}" in text


def test_indian_grouping_and_other_currencies():
    big = b"date,amount,category\n2026-01-01,1234567.5,Rent\n2026-01-02,10,Food\n"
    assert "₹12,34,567.50" in render(big)[2]
    _, _, usd = render(big, symbol="$", code="USD")
    assert "$1,234,567.50" in usd and "₹" not in usd


def test_filters_are_described():
    _, _, text = render(
        filters={"start_date": "2026-02-01", "end_date": None, "categories": ["Food"]}
    )
    assert "Filters applied" in text and "categories: Food" in text and "2026-02-01" in text


def test_user_text_cannot_break_the_layout():
    nasty = (
        b"date,amount,category,description\n"
        b'2026-01-01,5,"<b>Food</b> & <i>Co",<script>x</script> & more\n'
    )
    pdf, _, text = render(nasty)
    assert pdf.startswith(b"%PDF") and "&" in text


def test_single_expense_report():
    _, reader, text = render(b"date,amount,category\n2026-01-01,99.5,Food\n")
    assert "₹99.50" in text and "(1 day)" in text
    assert len(reader.pages) >= 1


def test_short_range_uses_daily_and_long_range_weekly_trend():
    assert "Daily spend" in render()[2]
    months = "".join(f"2025-{m:02d}-15,{m * 10},Food\n" for m in range(1, 13))
    assert "Weekly spend" in render(("date,amount,category\n" + months).encode())[2]


def test_many_categories_are_summarised():
    rows = "".join(f"2026-01-{i % 28 + 1:02d},{i + 1},Cat{i:02d}\n" for i in range(30))
    _, _, text = render(("date,amount,category\n" + rows).encode())
    assert "18 other categories" in text


def test_data_quality_lists_adjustments_and_can_be_omitted():
    messy = (
        b"date,amount,category\n2026-01-01,5,Food\n2026-01-01,5,Food\n"
        b"bad,1,Food\n2026-01-02,-3,Food\n"
    )
    _, _, text = render(messy)
    assert "1 of 4 rows were usable" in text
    assert (
        "Duplicate row" in text and "Unreadable date" in text and "Zero or negative amount" in text
    )
    assert "Data quality" not in render(cleaning=None)[2]


def test_dataset_warnings_are_noted():
    assert "Note: Ignored column(s): Ref." in render(warnings=["Ignored column(s): Ref."])[2]


def test_report_filename_is_safe():
    assert report_filename("March 2026 (final).xlsx", date(2026, 4, 2)) == (
        "expense-report-March-2026--final-2026-04-02.pdf"
    )
    assert (
        report_filename("../../etc/passwd", date(2026, 4, 2))
        == "expense-report-passwd-2026-04-02.pdf"
    )
    assert report_filename("???.csv", date(2026, 4, 2)) == "expense-report-dataset-2026-04-02.pdf"
