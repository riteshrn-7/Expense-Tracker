"""Breakdowns, trends and rankings over a cleaned expense table."""

import pandas as pd

from app.services.calculations import money

UNSPECIFIED = "Unspecified"


def breakdown(df: pd.DataFrame, column: str) -> dict:
    """Group spending by ``column`` (category or payment_method), largest first.

    Blank payment methods are grouped as "Unspecified".
    """
    labels = df[column].where(df[column] != "", UNSPECIFIED)
    grouped = df.groupby(labels)["amount"].agg(total="sum", count="count", average="mean")
    grouped = grouped.sort_values("total", ascending=False, kind="stable")
    total = float(df["amount"].sum())
    items = [
        {
            column: str(name),
            "total": money(row["total"]),
            "count": int(row["count"]),
            "share": round(float(row["total"]) / total, 4) if total else 0.0,
            "average": money(row["average"]),
        }
        for name, row in grouped.iterrows()
    ]
    return {"total": money(total), "items": items}


GRANULARITIES = {
    "daily": ("D", "%Y-%m-%d"),
    "weekly": ("W-MON", "%Y-%m-%d"),
    "monthly": ("MS", "%Y-%m"),
}


def trends(df: pd.DataFrame, granularity: str = "monthly") -> dict:
    """Spend per day, ISO week (labelled by its Monday) or month.

    Periods without spending inside the data's date range are included as zeros so
    charts show real gaps instead of joining distant points.
    """
    if granularity not in GRANULARITIES:
        raise ValueError(f"granularity must be one of {sorted(GRANULARITIES)}")
    rule, label_format = GRANULARITIES[granularity]
    series = df.set_index("date")["amount"]
    if granularity == "weekly":
        grouped = series.resample(rule, label="left", closed="left")
    else:
        grouped = series.resample(rule)
    agg = grouped.agg(["sum", "count"])
    points = [
        {
            "period": idx.strftime(label_format),
            "total": money(row["sum"]),
            "count": int(row["count"]),
        }
        for idx, row in agg.iterrows()
    ]
    return {"granularity": granularity, "points": points}


def top_expenses(df: pd.DataFrame, limit: int = 10) -> dict:
    ranked = df.sort_values(["amount", "date"], ascending=[False, True], kind="stable").head(limit)
    return {
        "items": [
            {
                "date": row["date"].date().isoformat(),
                "amount": money(row["amount"]),
                "category": row["category"],
                "description": row["description"],
            }
            for _, row in ranked.iterrows()
        ]
    }


def monthly_by_category(df: pd.DataFrame) -> dict:
    """Stacked-bar data: one value per category for every month in the range (zeros included)."""
    months = pd.period_range(df["date"].min(), df["date"].max(), freq="M")
    pivot = (
        df.assign(period=df["date"].dt.to_period("M"))
        .pivot_table(
            index="period", columns="category", values="amount", aggfunc="sum", fill_value=0
        )
        .reindex(months, fill_value=0)
    )
    order = pivot.sum().sort_values(ascending=False, kind="stable").index
    return {
        "periods": [str(m) for m in months],
        "series": [{"category": str(c), "totals": [money(v) for v in pivot[c]]} for c in order],
    }


def dashboard_bundle(df: pd.DataFrame) -> dict:
    """Every aggregate the dashboard and the PDF report need, computed once."""
    from app.services import calculations

    return {
        "summary": calculations.summary(df),
        "statistics": calculations.statistics(df),
        "by_category": breakdown(df, "category"),
        "by_payment_method": breakdown(df, "payment_method"),
        "by_month": {**trends(df, "monthly"), **monthly_by_category(df)},
        "trend": trends(df, "daily"),
        "top_expenses": top_expenses(df, 10),
    }
