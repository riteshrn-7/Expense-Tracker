"""Headline numbers for a cleaned expense table (columns: date, amount, category, ...)."""

import pandas as pd


def money(value: float) -> float:
    return round(float(value), 2)


def date_range(df: pd.DataFrame) -> dict[str, str]:
    return {
        "start": df["date"].min().date().isoformat(),
        "end": df["date"].max().date().isoformat(),
    }


def summary(df: pd.DataFrame) -> dict:
    """Totals and descriptive statistics. ``df`` must be non-empty."""
    amounts = df["amount"]
    start, end = df["date"].min(), df["date"].max()
    days = (end - start).days + 1
    by_category = df.groupby("category")["amount"].sum().sort_values(ascending=False, kind="stable")
    total = amounts.sum()
    return {
        "count": int(len(df)),
        "total": money(total),
        "mean": money(amounts.mean()),
        "median": money(amounts.median()),
        "std": money(amounts.std(ddof=1)) if len(df) > 1 else 0.0,
        "min": money(amounts.min()),
        "max": money(amounts.max()),
        "average_per_day": money(total / days),
        "days": int(days),
        "highest_category": {
            "name": str(by_category.index[0]),
            "total": money(by_category.iloc[0]),
        },
        "date_range": date_range(df),
    }
