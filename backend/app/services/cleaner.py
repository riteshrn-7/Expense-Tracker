"""Value-level cleaning of a validated table.

Built up in stages: text and labels (this section), amounts and dates, then row
dropping and the report. Every function returns counts so the report can say exactly
what was changed.
"""

import re

import pandas as pd

MISSING_TOKENS = {"", "nan", "none", "null", "nil", "n/a", "na", "#n/a", "-", "--", "?"}

_SPACES = re.compile(r"\s+")


def normalise_text(series: pd.Series) -> tuple[pd.Series, int]:
    """Trim, collapse inner whitespace and blank out placeholder tokens.

    Returns the cleaned series and how many cells were altered.
    """
    original = series.fillna("").astype(str)
    collapsed = original.map(lambda v: _SPACES.sub(" ", v).strip())
    cleaned = collapsed.where(~collapsed.str.lower().isin(MISSING_TOKENS), "")
    changed = int((cleaned != original).sum())
    return cleaned, changed


ACRONYMS = {
    "UPI",
    "NEFT",
    "IMPS",
    "RTGS",
    "ATM",
    "EMI",
    "NFC",
    "SIP",
    "GST",
    "EV",
    "TV",
    "SMS",
    "ID",
}


def _title_word(word: str) -> str:
    return word.upper() if word.upper() in ACRONYMS else word[:1].upper() + word[1:].lower()


def title_label(value: str) -> str:
    """'food & DRINK' -> 'Food & Drink'; 'upi' -> 'UPI'; keeps apostrophes sane."""
    return " ".join(_title_word(w) for w in value.split(" "))


def normalise_labels(df: pd.DataFrame, default_category: str | None = None) -> dict[str, int]:
    """Clean description/category/payment_method in place and return fix counters."""
    fixes = {"text_trimmed": 0, "categories_normalised": 0, "missing_category_filled": 0}

    for col in ("description", "category", "payment_method"):
        df[col], changed = normalise_text(df[col])
        fixes["text_trimmed"] += changed

    for col in ("category", "payment_method"):
        titled = df[col].map(title_label)
        if col == "category":
            fixes["categories_normalised"] = int(((titled != df[col]) & (df[col] != "")).sum())
        df[col] = titled

    if default_category:
        blank = df["category"] == ""
        fixes["missing_category_filled"] = int(blank.sum())
        df.loc[blank, "category"] = default_category
    return fixes


# ---------------------------------------------------------------- amounts

_SYMBOLS = re.compile(r"[^A-Za-z\d.,\-+() ]")
_LEADING_CODE = re.compile(r"^\s*[A-Za-z]+\.?\s*")
_TRAILING_CODE = re.compile(r"\s*[A-Za-z]+\.?\s*$")
_SPACE_THOUSANDS = re.compile(r"^\d{1,3}( \d{3})+([.,]\d+)?$")
_PLAIN_NUMBER = re.compile(r"^-?(\d+(\.\d+)?|\.\d+)$")


def parse_amount(text: str) -> float | None:
    """Parse a money string into a float, or None when it is not a clear number.

    Handles currency symbols/codes ("$", "Rs.", "USD"), thousands separators in both
    "1,234.56" and "1.234,56" styles, "(12.50)" as negative and trailing/leading signs.
    """
    value = str(text).strip()
    if not value:
        return None
    value = _SYMBOLS.sub("", value)
    value = _TRAILING_CODE.sub("", _LEADING_CODE.sub("", value)).strip()
    if not value or re.search(r"[A-Za-z]", value):
        return None  # empty, or letters in the middle of a number ("12abc34")

    negative = False
    if value.startswith("(") and value.endswith(")"):
        negative, value = True, value[1:-1].strip()
    if "(" in value or ")" in value:
        return None
    if value.startswith("+"):
        value = value[1:].strip()
    if value.startswith("-"):
        negative, value = not negative if negative else True, value[1:].strip()
    elif value.endswith("-"):
        negative, value = True, value[:-1].strip()
    if "-" in value or "+" in value:
        return None

    if " " in value:
        if not _SPACE_THOUSANDS.match(value):
            return None
        value = value.replace(" ", "")

    if "," in value and "." in value:
        decimal = "," if value.rfind(",") > value.rfind(".") else "."
        thousands = "." if decimal == "," else ","
        value = value.replace(thousands, "").replace(decimal, ".")
    elif "," in value:
        head, _, tail = value.rpartition(",")
        if value.count(",") == 1 and len(tail) in (1, 2):
            value = f"{head}.{tail}"
        elif len(tail) == 3:
            value = value.replace(",", "")
        else:
            return None
    elif value.count(".") > 1:
        parts = value.split(".")
        if not all(len(p) == 3 for p in parts[1:]):
            return None
        value = value.replace(".", "")

    if not _PLAIN_NUMBER.match(value):
        return None
    number = float(value)
    return -number if negative else number


# ------------------------------------------------------------------ dates

_EXCEL_EPOCH = pd.Timestamp("1899-12-30")
_YEAR_FIRST = re.compile(r"^\d{4}[-/.]\d{1,2}[-/.]\d{1,2}")
_MIN_YEAR, _MAX_YEAR = 1900, 2100


def parse_date(text: str, dayfirst: bool = False) -> pd.Timestamp | None:
    """Parse one date string to a midnight Timestamp, or None if it is not a real date."""
    value = str(text).strip()
    if not value:
        return None
    try:
        if value.isdigit() and len(value) == 8:
            ts = pd.to_datetime(value, format="%Y%m%d")
        elif value.isdigit() and 4 <= len(value) <= 6:
            ts = _EXCEL_EPOCH + pd.Timedelta(days=int(value))  # Excel serial number
        else:
            # Year-first (ISO-style) dates are unambiguous; never read them day-first.
            first = False if _YEAR_FIRST.match(value) else dayfirst
            ts = pd.to_datetime(value, dayfirst=first, format="mixed")
    except (ValueError, OverflowError, TypeError):
        return None
    if ts is pd.NaT or pd.isna(ts):
        return None
    if ts.tzinfo is not None:
        ts = ts.tz_localize(None)
    ts = ts.normalize()
    return ts if _MIN_YEAR <= ts.year <= _MAX_YEAR else None


def parse_dates(series: pd.Series, dayfirst: bool = False) -> pd.Series:
    """Vectorised wrapper: parses each distinct value once. Unparseable -> NaT."""
    cache = {v: parse_date(v, dayfirst) for v in series.unique()}
    return pd.to_datetime(series.map(cache))


# --------------------------------------------------------------- pipeline

from dataclasses import dataclass  # noqa: E402

from app.errors import NoValidRows  # noqa: E402
from app.services.validator import ROW_COLUMN  # noqa: E402

DROP_REASONS = (
    "missing_date",
    "invalid_date",
    "missing_amount",
    "invalid_amount",
    "missing_category",
    "non_positive_amount",
    "duplicate",
)
MAX_REPORTED_DROPS = 200
_DEDUPE_COLUMNS = ["date", "amount", "category", "description", "payment_method"]


@dataclass
class CleanOptions:
    dayfirst: bool = False
    drop_duplicates: bool = True
    default_category: str | None = None  # None: rows without a category are dropped


def clean_table(
    raw: pd.DataFrame, options: CleanOptions | None = None
) -> tuple[pd.DataFrame, dict]:
    """Clean a validated table. Returns ``(clean_df, report)``.

    ``clean_df`` has columns date (datetime64), amount (float), category, description,
    payment_method. Raises NoValidRows if nothing usable remains.
    """
    opts = options or CleanOptions()
    df = raw.copy()
    rows_before = len(df)
    fixes = normalise_labels(df, (opts.default_category or "").strip() or None)

    raw_date = df["date"].fillna("").astype(str).str.strip()
    raw_amount = df["amount"].fillna("").astype(str).str.strip()
    df["date"] = parse_dates(raw_date, opts.dayfirst)
    df["amount"] = raw_amount.map(parse_amount)

    reason = pd.Series("", index=df.index, dtype=object)
    value = pd.Series("", index=df.index, dtype=object)

    def mark(mask: pd.Series, why: str, shown: pd.Series) -> None:
        free = mask & (reason == "")
        reason[free] = why
        value[free] = shown[free]

    mark(raw_date == "", "missing_date", raw_date)
    mark(df["date"].isna(), "invalid_date", raw_date)
    mark(raw_amount == "", "missing_amount", raw_amount)
    mark(df["amount"].isna(), "invalid_amount", raw_amount)
    mark(df["category"] == "", "missing_category", df["description"])
    mark(df["amount"].fillna(1) <= 0, "non_positive_amount", raw_amount)

    keep = reason == ""
    if opts.drop_duplicates:
        dup = df[keep].duplicated(subset=_DEDUPE_COLUMNS, keep="first")
        dup_index = dup[dup].index
        reason[dup_index] = "duplicate"
        value[dup_index] = ""
        keep = reason == ""

    dropped = {r: int((reason == r).sum()) for r in DROP_REASONS}
    drops = df.loc[~keep, ROW_COLUMN]
    dropped_rows = [
        {"row": int(row), "reason": reason[idx], "value": value[idx]}
        for idx, row in drops.head(MAX_REPORTED_DROPS).items()
    ]

    clean = df.loc[keep, _DEDUPE_COLUMNS].copy()
    clean["amount"] = clean["amount"].astype(float).round(2)
    clean = clean.sort_values("date", kind="stable").reset_index(drop=True)

    if clean.empty:
        raise NoValidRows(
            "No usable rows remained after cleaning.",
            {"rows_before": rows_before, "dropped": dropped, "dropped_rows": dropped_rows},
        )

    report = {
        "rows_before": rows_before,
        "rows_after": len(clean),
        "dropped": dropped,
        "dropped_rows": dropped_rows,
        "dropped_rows_truncated": int((~keep).sum()) > MAX_REPORTED_DROPS,
        "fixes": fixes,
        "date_range": {
            "start": clean["date"].min().date().isoformat(),
            "end": clean["date"].max().date().isoformat(),
        },
    }
    return clean, report
