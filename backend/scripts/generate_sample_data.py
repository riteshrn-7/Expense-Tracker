"""Regenerate test fixtures (backend/tests/fixtures) and demo files (docs/samples).

Run from the backend directory:  python scripts/generate_sample_data.py
Output is deterministic, so re-running produces identical files.
"""

import io
import json
import random
from datetime import date, timedelta
from pathlib import Path

import pandas as pd
import xlwt

ROOT = Path(__file__).resolve().parents[2]
FIXTURES = ROOT / "backend" / "tests" / "fixtures"
SAMPLES = ROOT / "docs" / "samples"

HEADER = ["date", "amount", "category", "description", "payment_method"]
TINY = [
    ["2024-01-05", "250.50", "Food", "Lunch", "UPI"],
    ["2024-01-06", "1200", "Transport", "Cab", "Card"],
    ["2024-01-07", "15000", "Rent", "January rent", "Bank Transfer"],
]


def write(path: Path, data: bytes | str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(data.encode("utf-8") if isinstance(data, str) else data)


def to_xlsx(frame: pd.DataFrame) -> bytes:
    buf = io.BytesIO()
    frame.to_excel(buf, index=False)
    return buf.getvalue()


def to_xls(rows: list[list[str]]) -> bytes:
    book = xlwt.Workbook()
    sheet = book.add_sheet("Expenses")
    for r, row in enumerate(rows):
        for c, value in enumerate(row):
            sheet.write(r, c, value)
    buf = io.BytesIO()
    book.save(buf)
    return buf.getvalue()


def generate_fixtures() -> None:
    csv_lines = [",".join(HEADER), *(",".join(r) for r in TINY)]
    write(FIXTURES / "basic.csv", "\n".join(csv_lines) + "\n")
    write(FIXTURES / "semicolon.csv", "\n".join(";".join(r.split(",")) for r in csv_lines) + "\n")
    write(FIXTURES / "bom_utf8.csv", b"\xef\xbb\xbf" + ("\n".join(csv_lines) + "\n").encode())
    records = [dict(zip(HEADER, row, strict=True)) for row in TINY]
    write(FIXTURES / "flat.json", json.dumps(records, indent=2))
    write(FIXTURES / "wrapped.json", json.dumps({"expenses": records, "currency": "INR"}))
    nested = [{**r, "meta": {"source": "bank"}} for r in records]
    write(FIXTURES / "nested.json", json.dumps(nested))
    frame = pd.DataFrame(TINY, columns=HEADER)
    write(FIXTURES / "basic.xlsx", to_xlsx(frame))
    write(FIXTURES / "legacy.xls", to_xls([HEADER, *TINY]))
    # Deliberately invalid inputs
    write(FIXTURES / "empty.csv", b"")
    write(FIXTURES / "headers_only.csv", ",".join(HEADER) + "\n")
    write(FIXTURES / "invalid.json", '{"expenses": [')
    write(FIXTURES / "fake.xlsx", "date,amount\n2024-01-05,10\n")  # CSV text pretending to be xlsx
    write(FIXTURES / "corrupt.xlsx", b"PK\x03\x04 not really a workbook")
    write(FIXTURES / "notes.txt", "not an expense file")


# Hand-written so each defect is intentional and documented for the cleaning stage.
MESSY_HEADER = ["Txn Date", "Amt", "Type", "Notes", "Mode"]
MESSY_ROWS = [
    ["05/01/2024", "₹1,250.00", "food", "Groceries", "UPI"],
    ["2024-01-06", "300", "  Transport ", "Metro card", "Card"],
    ["Jan 7, 2024", "15000", "RENT", "January rent", "Bank Transfer"],
    ["2024-01-08", "(450)", "Shopping", "Refund-like negative", "Card"],  # parentheses
    ["2024-01-09", "abc", "Food", "Amount is text", "Cash"],  # invalid amount
    ["not a date", "120", "Food", "Bad date", "Cash"],  # invalid date
    ["2024-01-10", "", "Utilities", "Missing amount", "UPI"],  # missing amount
    ["2024-01-11", "800", "", "Missing category", "UPI"],  # missing category
    ["2024-01-12", "60", "Food", "Tea", ""],  # optional field blank
    ["2024-01-12", "60", "Food", "Tea", ""],  # exact duplicate
    ["2024-01-13", "0", "Food", "Zero amount", "Cash"],  # zero
    ["2024-01-14", "-200", "Health", "Negative amount", "Card"],
    ["14-01-2024", "$99.99", "Entertainment", "Movie", "Card"],
    ["2024/01/15", "2,400", "education", "Course fee", "UPI"],
    ["", "", "", "", ""],  # blank row
]


def generate_samples() -> None:
    rng = random.Random(42)
    ranges = {
        "Food": (80, 900),
        "Transport": (40, 1500),
        "Utilities": (300, 2500),
        "Shopping": (200, 6000),
        "Health": (150, 3500),
        "Entertainment": (150, 2000),
        "Education": (500, 8000),
    }
    methods = ["UPI", "Card", "Cash", "Bank Transfer"]
    rows = []
    start = date(2024, 1, 1)
    for month in range(6):
        rows.append(
            [
                date(2024, month + 1, 1).isoformat(),
                "15000.00",
                "Rent",
                "Monthly rent",
                "Bank Transfer",
            ]
        )
    for _ in range(114):
        day = start + timedelta(days=rng.randrange(0, 182))
        category = rng.choices(list(ranges), weights=[10, 6, 2, 3, 1, 2, 1])[0]
        lo, hi = ranges[category]
        amount = f"{rng.uniform(lo, hi):.2f}"
        rows.append([day.isoformat(), amount, category, f"{category} expense", rng.choice(methods)])
    rows.sort(key=lambda r: r[0])
    frame = pd.DataFrame(rows, columns=HEADER)
    write(SAMPLES / "expenses_clean.csv", frame.to_csv(index=False))
    write(SAMPLES / "expenses_clean.xlsx", to_xlsx(frame))
    records = [dict(zip(HEADER, r, strict=True)) for r in rows]
    write(SAMPLES / "expenses_clean.json", json.dumps({"expenses": records}, indent=2))
    messy = pd.DataFrame(MESSY_ROWS, columns=MESSY_HEADER)
    write(SAMPLES / "expenses_messy.csv", messy.to_csv(index=False))
    write(SAMPLES / "expenses_messy.xlsx", to_xlsx(messy))


if __name__ == "__main__":
    generate_fixtures()
    generate_samples()
    print(f"Wrote fixtures to {FIXTURES} and samples to {SAMPLES}")
