"""Map arbitrary uploaded headers onto the canonical expense columns."""

import re
from dataclasses import dataclass, field

import pandas as pd

from app.core.exceptions import MissingRequiredColumnsError
from app.schemas.expense import CANONICAL_COLUMNS, REQUIRED_COLUMNS

# Canonical column -> accepted header names (compared after normalisation).
ALIASES: dict[str, tuple[str, ...]] = {
    "date": (
        "date", "txn date", "transaction date", "trans date", "expense date", "purchase date",
        "posted date", "dt", "day",
    ),
    "amount": (
        "amount", "amt", "cost", "price", "total", "spent", "value", "debit", "paid",
        "expense amount", "transaction amount", "txn amount", "sum",
    ),
    "category": (
        "category", "cat", "type", "expense type", "expense category", "head", "group",
    ),
    "description": (
        "description", "desc", "notes", "note", "details", "memo", "remarks", "narration",
        "particulars", "item",
    ),
    "payment_method": (
        "payment method", "payment mode", "pay mode", "mode", "method", "paid by", "payment",
    ),
}  # fmt: skip


def normalize_header(name: object) -> str:
    """Lower-case and reduce to letters/digits, so 'Txn_Date', 'txn-date', 'TXN DATE' all match."""
    return re.sub(r"[^a-z0-9]+", "", str(name).lower())


_LOOKUP: dict[str, str] = {
    normalize_header(alias): canonical for canonical, names in ALIASES.items() for alias in names
}


@dataclass
class ColumnMapping:
    """Result of matching uploaded headers to canonical columns."""

    mapping: dict[str, str] = field(default_factory=dict)  # raw header -> canonical name
    ignored: list[str] = field(default_factory=list)  # headers not used (unknown or duplicate)
    missing_required: list[str] = field(default_factory=list)

    @property
    def is_complete(self) -> bool:
        return not self.missing_required


def map_columns(columns: list[str]) -> ColumnMapping:
    """First header matching a canonical column wins; later duplicates are ignored."""
    result = ColumnMapping()
    claimed: set[str] = set()
    for raw in columns:
        canonical = _LOOKUP.get(normalize_header(raw))
        if canonical is None or canonical in claimed:
            result.ignored.append(raw)
            continue
        claimed.add(canonical)
        result.mapping[raw] = canonical
    result.missing_required = [c for c in REQUIRED_COLUMNS if c not in claimed]
    return result


def apply_mapping(frame: pd.DataFrame) -> tuple[pd.DataFrame, ColumnMapping]:
    """Return a frame with exactly the canonical columns (optional ones added empty).

    Raises ``MissingRequiredColumnsError`` listing what was found, so users can fix their file.
    """
    detected = map_columns([str(c) for c in frame.columns])
    if not detected.is_complete:
        raise MissingRequiredColumnsError(
            "Could not find required column(s): " + ", ".join(detected.missing_required) + ".",
            {
                "missing": detected.missing_required,
                "found_columns": [str(c) for c in frame.columns],
                "accepted_names": {c: list(ALIASES[c]) for c in detected.missing_required},
            },
        )
    renamed = frame[list(detected.mapping)].rename(columns=detected.mapping)
    for column in CANONICAL_COLUMNS:
        if column not in renamed.columns:
            renamed[column] = None
    return renamed[list(CANONICAL_COLUMNS)].reset_index(drop=True), detected
