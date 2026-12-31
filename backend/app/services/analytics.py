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
