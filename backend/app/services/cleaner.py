"""Value-level cleaning of a validated table.

Built up in stages: text and labels (this section), amounts and dates, then row
dropping and the report. Every function returns counts so the report can say exactly
what was changed.
"""
import re

import pandas as pd

DEFAULT_CATEGORY = "Uncategorized"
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


def title_label(value: str) -> str:
    """'food & DRINK' -> 'Food & Drink'; keeps apostrophes sane ("mcdonald's" -> "Mcdonald's")."""
    return " ".join(w[:1].upper() + w[1:].lower() for w in value.split(" "))


def normalise_labels(df: pd.DataFrame, default_category: str = DEFAULT_CATEGORY) -> dict[str, int]:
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

    blank = df["category"] == ""
    fixes["missing_category_filled"] = int(blank.sum())
    df.loc[blank, "category"] = default_category
    return fixes
