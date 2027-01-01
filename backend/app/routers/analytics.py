"""Expense listing, summary and analytics endpoints. All require a cleaned dataset."""

import math
from datetime import date
from typing import Annotated, Literal

import pandas as pd
from fastapi import APIRouter, Depends, Query

from app.deps import StoreDep
from app.routers.datasets import cleaned
from app.services import analytics, calculations
from app.services.filters import Filters, apply_filters, require_rows

router = APIRouter(prefix="/datasets/{dataset_id}", tags=["analytics"])


def get_filters(
    start_date: date | None = None,
    end_date: date | None = None,
    categories: Annotated[list[str] | None, Query()] = None,
) -> Filters:
    return Filters(start_date, end_date, tuple(categories or ()))


FiltersDep = Annotated[Filters, Depends(get_filters)]


def frame_for(store, dataset_id: str, filters: Filters) -> pd.DataFrame:
    """Cleaned rows for a dataset with filters applied; 404 when nothing matches."""
    return require_rows(cleaned(store.get(dataset_id)).clean, filters)


@router.get("/expenses")
def list_expenses(
    dataset_id: str,
    store: StoreDep,
    filters: FiltersDep,
    page: Annotated[int, Query(ge=1)] = 1,
    page_size: Annotated[int, Query(ge=1, le=1000)] = 100,
    search: Annotated[str | None, Query(max_length=100)] = None,
    sort: Literal["date", "amount"] = "date",
    order: Literal["asc", "desc"] = "desc",
) -> dict:
    df = apply_filters(cleaned(store.get(dataset_id)).clean, filters)
    if search and search.strip():
        needle = search.strip().lower()
        hay = df["description"].str.lower() + " " + df["category"].str.lower()
        df = df[hay.str.contains(needle, regex=False)]
    df = df.sort_values([sort, "date"], ascending=order == "asc", kind="stable")
    total = len(df)
    window = df.iloc[(page - 1) * page_size : page * page_size]
    items = [
        {
            "date": r.date.date().isoformat(),
            "amount": calculations.money(r.amount),
            "category": r.category,
            "description": r.description,
            "payment_method": r.payment_method,
        }
        for r in window.itertuples()
    ]
    return {
        "total": total,
        "page": page,
        "page_size": page_size,
        "pages": math.ceil(total / page_size),
        "items": items,
        "filters": filters.as_dict(),
    }


@router.get("/summary")
def summary(dataset_id: str, store: StoreDep, filters: FiltersDep) -> dict:
    return calculations.summary(frame_for(store, dataset_id, filters))


@router.get("/analytics/statistics")
def statistics(dataset_id: str, store: StoreDep, filters: FiltersDep) -> dict:
    return calculations.statistics(frame_for(store, dataset_id, filters))


@router.get("/analytics/by-category")
def by_category(dataset_id: str, store: StoreDep, filters: FiltersDep) -> dict:
    return analytics.breakdown(frame_for(store, dataset_id, filters), "category")


@router.get("/analytics/by-payment-method")
def by_payment_method(dataset_id: str, store: StoreDep, filters: FiltersDep) -> dict:
    return analytics.breakdown(frame_for(store, dataset_id, filters), "payment_method")


@router.get("/analytics/by-month")
def by_month(dataset_id: str, store: StoreDep, filters: FiltersDep) -> dict:
    df = frame_for(store, dataset_id, filters)
    return {**analytics.trends(df, "monthly"), **analytics.monthly_by_category(df)}


@router.get("/analytics/trend")
def trend(
    dataset_id: str,
    store: StoreDep,
    filters: FiltersDep,
    granularity: Literal["daily", "weekly", "monthly"] = "daily",
) -> dict:
    return analytics.trends(frame_for(store, dataset_id, filters), granularity)


@router.get("/analytics/top-expenses")
def top_expenses(
    dataset_id: str,
    store: StoreDep,
    filters: FiltersDep,
    limit: Annotated[int, Query(ge=1, le=100)] = 10,
) -> dict:
    return analytics.top_expenses(frame_for(store, dataset_id, filters), limit)


@router.get("/analytics/dashboard")
def dashboard(dataset_id: str, store: StoreDep, filters: FiltersDep) -> dict:
    """Everything the dashboard needs in one round trip."""
    ds = cleaned(store.get(dataset_id))
    df = require_rows(ds.clean, filters)
    return {
        "dataset_id": ds.id,
        "filename": ds.filename,
        "filters": filters.as_dict(),
        "available_categories": sorted(ds.clean["category"].unique()),
        "summary": calculations.summary(df),
        "statistics": calculations.statistics(df),
        "by_category": analytics.breakdown(df, "category"),
        "by_payment_method": analytics.breakdown(df, "payment_method"),
        "by_month": {**analytics.trends(df, "monthly"), **analytics.monthly_by_category(df)},
        "trend": analytics.trends(df, "daily"),
        "top_expenses": analytics.top_expenses(df, 10),
    }
