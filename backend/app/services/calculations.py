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


def statistics(df: pd.DataFrame) -> dict:
    """:func:`summary` plus distribution and calendar statistics for the detail view."""
    base = summary(df)
    amounts = df["amount"]
    daily = df.groupby("date")["amount"].sum()
    monthly = df.groupby(df["date"].dt.to_period("M"))["amount"].sum()
    busiest_day = daily.idxmax()
    top_month = monthly.idxmax()
    return {
        **base,
        "q1": money(amounts.quantile(0.25)),
        "q3": money(amounts.quantile(0.75)),
        "p90": money(amounts.quantile(0.9)),
        "active_days": int(daily.size),
        "average_per_active_day": money(daily.mean()),
        "average_per_month": money(monthly.mean()),
        "months": int(monthly.size),
        "categories": int(df["category"].nunique()),
        "busiest_day": {"date": busiest_day.date().isoformat(), "total": money(daily.max())},
        "highest_month": {"period": str(top_month), "total": money(monthly.max())},
    }
