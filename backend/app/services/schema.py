"""Canonical expense columns and header alias matching."""

import re

REQUIRED = ("date", "amount")
OPTIONAL = ("category", "description", "payment_method")
CANONICAL = ("date", "amount", "category", "description", "payment_method")

ALIASES: dict[str, tuple[str, ...]] = {
    "date": (
        "date",
        "transaction date",
        "txn date",
        "expense date",
        "posted date",
        "day",
        "datetime",
        "timestamp",
    ),
    "amount": (
        "amount",
        "cost",
        "price",
        "total",
        "expense",
        "expense amount",
        "value",
        "spent",
        "debit",
        "sum",
    ),
    "category": ("category", "type", "expense category", "expense type", "group", "tag", "head"),
    "description": (
        "description",
        "details",
        "detail",
        "notes",
        "note",
        "memo",
        "merchant",
        "vendor",
        "payee",
        "item",
        "narration",
        "remarks",
    ),
    "payment_method": (
        "payment method",
        "payment",
        "payment mode",
        "payment type",
        "paid by",
        "method",
        "account",
        "card",
        "mode",
    ),
}


def normalise_header(header: object) -> str:
    text = str(header).replace("\ufeff", "").strip().lower()
    return re.sub(r"[\s_\-./]+", " ", text).strip()


def map_columns(headers: list[object]) -> tuple[dict[str, str], list[str]]:
    """Map original headers to canonical names.

    Returns ``(mapping, ignored)`` where mapping is ``{original_header: canonical}``.
    The first header matching a canonical column wins; later matches are ignored.
    """
    lookup = {alias: canon for canon, aliases in ALIASES.items() for alias in aliases}
    mapping: dict[str, str] = {}
    used: set[str] = set()
    ignored: list[str] = []
    for header in headers:
        canon = lookup.get(normalise_header(header))
        if canon and canon not in used:
            mapping[str(header)] = canon
            used.add(canon)
        else:
            ignored.append(str(header))
    return mapping, ignored
