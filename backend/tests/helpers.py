"""Builders for in-memory test files."""

import io
from datetime import date, datetime

import xlwt
from openpyxl import Workbook

ROWS = [
    ["Date", "Amount", "Category", "Description", "Payment Method"],
    [date(2026, 1, 5), 12.5, "food", "Lunch", "card"],
    [date(2026, 1, 6), 1200, "Rent", "January rent", "bank transfer"],
    [datetime(2026, 1, 7, 9, 30), 45.25, "Travel", "Taxi", "cash"],
]


def make_xlsx(rows=ROWS, extra_empty_first=False) -> bytes:
    wb = Workbook()
    ws = wb.active
    if extra_empty_first:
        ws.title = "Empty"
        ws = wb.create_sheet("Expenses")
    for row in rows:
        ws.append(row)
    buf = io.BytesIO()
    wb.save(buf)
    return buf.getvalue()


def make_xls(rows=ROWS) -> bytes:
    wb = xlwt.Workbook()
    ws = wb.add_sheet("Expenses")
    date_style = xlwt.easyxf(num_format_str="YYYY-MM-DD")
    for r, row in enumerate(rows):
        for c, value in enumerate(row):
            if isinstance(value, (date, datetime)):
                ws.write(r, c, value, date_style)
            else:
                ws.write(r, c, value)
    buf = io.BytesIO()
    wb.save(buf)
    return buf.getvalue()
