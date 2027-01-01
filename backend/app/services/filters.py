"""Date-range and category filters shared by expenses, analytics and reports."""

from dataclasses import dataclass, field
from datetime import date

import pandas as pd

from app.errors import InvalidFilter, NoDataInRange


@dataclass(frozen=True)
class Filters:
    start_date: date | None = None
    end_date: date | None = None
    categories: tuple[str, ...] = field(default_factory=tuple)

    def __post_init__(self) -> None:
        if self.start_date and self.end_date and self.start_date > self.end_date:
            raise InvalidFilter(
                "start_date must not be after end_date.",
                {"start_date": self.start_date.isoformat(), "end_date": self.end_date.isoformat()},
            )

    def as_dict(self) -> dict:
        return {
            "start_date": self.start_date.isoformat() if self.start_date else None,
            "end_date": self.end_date.isoformat() if self.end_date else None,
            "categories": list(self.categories),
        }

    @property
    def active(self) -> bool:
        return bool(self.start_date or self.end_date or self.categories)


def apply_filters(df: pd.DataFrame, filters: Filters) -> pd.DataFrame:
    """Return the rows matching ``filters`` (category names match case-insensitively)."""
    mask = pd.Series(True, index=df.index)
    if filters.start_date:
        mask &= df["date"] >= pd.Timestamp(filters.start_date)
    if filters.end_date:
        mask &= df["date"] <= pd.Timestamp(filters.end_date)
    if filters.categories:
        wanted = {c.strip().lower() for c in filters.categories if c.strip()}
        mask &= df["category"].str.lower().isin(wanted)
    return df[mask]


def require_rows(df: pd.DataFrame, filters: Filters) -> pd.DataFrame:
    """Like :func:`apply_filters` but raises NoDataInRange when nothing matches."""
    out = apply_filters(df, filters)
    if out.empty:
        raise NoDataInRange(
            "No expenses match the selected filters.", {"filters": filters.as_dict()}
        )
    return out
