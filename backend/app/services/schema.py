"""Canonical expense columns and header alias matching."""

import re

REQUIRED = ("date", "amount", "category")
OPTIONAL = ("description", "payment_method")
CANONICAL = ("date", "amount", "category", "description", "payment_method")

ALIASES: dict[str, tuple[str, ...]] = {
    "date": (
        "date", "txn date", "transaction date", "trans date", "expense date", "purchase date",
        "posted date", "dt", "day", "datetime", "timestamp",
    ),
    "amount": (
        "amount", "amt", "cost", "price", "total", "spent", "value", "debit", "paid",
        "expense amount", "transaction amount", "txn amount", "expense", "sum",
    ),
    "category": (
        "category", "cat", "type", "expense type", "expense category", "head", "group", "tag",
    ),
    "description": (
        "description", "desc", "notes", "note", "details", "detail", "memo", "remarks",
        "narration", "particulars", "item", "merchant", "vendor", "payee",
    ),
    "payment_method": (
        "payment method", "payment mode", "pay mode", "payment type", "mode", "method",
        "paid by", "payment", "card",
    ),
}  # fmt: skip


def normalise_header(header: object) -> str:
    """Lower-case and keep letters/digits only: 'Txn_Date', 'txn-date', 'TXN DATE' all match."""
    return re.sub(r"[^a-z0-9]+", "", str(header).replace("\ufeff", "").lower())


_LOOKUP = {
    normalise_header(alias): canon for canon, aliases in ALIASES.items() for alias in aliases
}


def map_columns(headers: list[object]) -> tuple[dict[str, str], list[str]]:
    """Map original headers to canonical names.

    Returns ``(mapping, ignored)`` where mapping is ``{original_header: canonical}``.
    The first header matching a canonical column wins; later matches are ignored.
    """
    mapping: dict[str, str] = {}
    used: set[str] = set()
    ignored: list[str] = []
    for header in headers:
        canon = _LOOKUP.get(normalise_header(header))
        if canon and canon not in used:
            mapping[str(header)] = canon
            used.add(canon)
        else:
            ignored.append(str(header))
    return mapping, ignored
