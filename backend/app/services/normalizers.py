"""Value-level parsers used by the cleaning pipeline. Invalid input yields NaN/NaT/None.

Nothing here raises for bad data: the pipeline counts the failures and reports them.
"""

import math
import re
from datetime import date, datetime, timedelta

import pandas as pd

# ---------------------------------------------------------------- amounts
_CURRENCY = re.compile(r"(?i)(₹|\$|€|£|¥|\brs\.?|\binr\b|\busd\b|\beur\b|\bgbp\b)")
_VALID_NUMBER = re.compile(r"^-?\d+(\.\d+)?$")


def parse_amount_value(value: object) -> float:
    """Parse '₹1,25,000.50', '(450)', '$99.99', '12,50' (decimal comma) or '1.234,56'.

    Parentheses and a leading '-' both mean negative; the pipeline decides what to do with
    negatives. Returns NaN when the value is missing or not a number.
    """
    if value is None or (isinstance(value, float) and math.isnan(value)) or pd.isna(value):
        return math.nan
    text = _CURRENCY.sub("", str(value)).replace("\u00a0", "").replace(" ", "").strip()
    if not text:
        return math.nan
    negative = text.startswith("(") and text.endswith(")")
    if negative:
        text = text[1:-1]
    if "," in text and "." in text:
        # Whichever separator comes last is the decimal mark.
        if text.rfind(",") > text.rfind("."):
            text = text.replace(".", "").replace(",", ".")
        else:
            text = text.replace(",", "")
    elif "," in text:
        # '12,50' -> decimal comma; '1,250' / '1,25,000' -> thousands separators.
        text = (
            text.replace(",", ".")
            if re.fullmatch(r"-?\d+,\d{1,2}", text)
            else text.replace(",", "")
        )
    if not _VALID_NUMBER.fullmatch(text):
        return math.nan
    number = float(text)
    return -abs(number) if negative else number


def parse_amounts(series: pd.Series) -> pd.Series:
    return series.map(parse_amount_value).astype("float64")


# ------------------------------------------------------------------ dates
_NUMERIC_DATE = re.compile(r"^\s*(\d{1,2})[/.\-](\d{1,2})[/.\-]\d{2,4}\s*$")
_EXCEL_SERIAL = re.compile(r"^\d{5}(\.\d+)?$")
_YEAR_FIRST = re.compile(r"^\d{4}[-/.]\d{1,2}[-/.]\d{1,2}")
_EXCEL_EPOCH = datetime(1899, 12, 30)
_MIN_YEAR, _MAX_YEAR = 1990, 2100


def infer_dayfirst(values: pd.Series, default: bool = True) -> bool:
    """Decide how ambiguous dates like 05/01/2024 should be read for a whole column.

    If any value has a first part above 12 the column is day-first; if any has a second part
    above 12 it is month-first; otherwise fall back to ``default`` (day-first, as in India).
    """
    day_first_votes = month_first_votes = 0
    for value in values.dropna():
        match = _NUMERIC_DATE.match(str(value))
        if not match:
            continue
        first, second = int(match.group(1)), int(match.group(2))
        day_first_votes += first > 12
        month_first_votes += second > 12
    if day_first_votes and not month_first_votes:
        return True
    if month_first_votes and not day_first_votes:
        return False
    return default


def _excel_serial_to_datetime(text: str) -> pd.Timestamp:
    return pd.Timestamp(_EXCEL_EPOCH + timedelta(days=float(text)))


def parse_dates(series: pd.Series, dayfirst: bool | None = None) -> tuple[pd.Series, bool]:
    """Parse a column of mixed-format dates. Returns (datetime64 series, dayfirst used).

    Handles ISO, '05/01/2024', '14-01-2024', 'Jan 7, 2024', '7 January 2024', Excel datetimes
    and Excel serial numbers. Unparseable or implausible (outside 1990-2100) values become NaT.
    """
    if dayfirst is None:
        dayfirst = infer_dayfirst(series)

    def convert(value: object) -> pd.Timestamp:
        if value is None or pd.isna(value):
            return pd.NaT
        if isinstance(value, datetime | date):
            parsed = pd.Timestamp(value)
        else:
            text = str(value).strip()
            if not text:
                return pd.NaT
            if _EXCEL_SERIAL.fullmatch(text):
                parsed = _excel_serial_to_datetime(text)
            else:
                # Year-first text is always Y-M-D. Passing dayfirst=True here would make
                # pandas read '2024-01-07' as 1 July, silently corrupting ISO dates.
                first = False if _YEAR_FIRST.match(text) else dayfirst
                parsed = pd.to_datetime(text, dayfirst=first, errors="coerce", format="mixed")
        if pd.isna(parsed) or not _MIN_YEAR <= parsed.year <= _MAX_YEAR:
            return pd.NaT
        return parsed.normalize()

    parsed = pd.Series([convert(v) for v in series], index=series.index, dtype="datetime64[ns]")
    return parsed, dayfirst


# ------------------------------------------------------------------- text
def clean_text(value: object) -> str | None:
    """Trim and collapse internal whitespace. Empty or missing becomes None."""
    if value is None or pd.isna(value):
        return None
    text = re.sub(r"\s+", " ", str(value)).strip()
    return text or None


def clean_category(value: object) -> str | None:
    """'  FOOD ' / 'food' -> 'Food'; 'bank   transfer' -> 'Bank Transfer'."""
    text = clean_text(value)
    return " ".join(word.capitalize() for word in text.split(" ")) if text else None
