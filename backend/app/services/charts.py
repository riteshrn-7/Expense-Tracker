"""Render the report charts as PNG bytes (matplotlib, headless)."""

import io
from datetime import datetime

import matplotlib

matplotlib.use("Agg")

import matplotlib.pyplot as plt  # noqa: E402
from matplotlib.ticker import FuncFormatter  # noqa: E402

from app.services.formatting import format_compact  # noqa: E402

PALETTE = ["#1f6b4a", "#c08a2d", "#a63d40", "#3d6b8c", "#7a8f3c", "#8a5a7d", "#4f9d91", "#8c7b6b"]
INK, MUTED, GRID = "#1d2a26", "#66736e", "#e3e7e4"
MAX_SLICES = 7  # the rest are grouped as "Other"
DPI = 200

plt.rcParams.update(
    {
        "font.family": "DejaVu Sans",
        "font.size": 9,
        "text.color": INK,
        "axes.edgecolor": GRID,
        "axes.labelcolor": MUTED,
        "xtick.color": MUTED,
        "ytick.color": MUTED,
        "axes.spines.top": False,
        "axes.spines.right": False,
    }
)


def _png(fig) -> bytes:
    buf = io.BytesIO()
    fig.savefig(buf, format="png", dpi=DPI, bbox_inches="tight", facecolor="white")
    plt.close(fig)
    return buf.getvalue()


def _axis_money(ax, symbol: str) -> None:
    ax.yaxis.set_major_formatter(FuncFormatter(lambda v, _: format_compact(v, symbol)))
    ax.grid(axis="y", color=GRID, linewidth=0.8)
    ax.set_axisbelow(True)


def _collapse(items: list[tuple[str, float]], keep: int) -> list[tuple[str, float]]:
    items = sorted(items, key=lambda i: i[1], reverse=True)
    if len(items) <= keep + 1:
        return items
    return [*items[:keep], ("Other", sum(v for _, v in items[keep:]))]


def _short_date(period: str) -> str:
    """'2026-01-05' -> '05 Jan' (week and month labels pass through unchanged)."""
    try:
        return datetime.strptime(period, "%Y-%m-%d").strftime("%d %b")
    except ValueError:
        return period


def category_chart(items: list[dict], symbol: str = "₹") -> bytes:
    """Donut of spend by category with a legend showing amount and share."""
    slices = _collapse([(i["category"], i["total"]) for i in items], MAX_SLICES)
    total = sum(v for _, v in slices) or 1
    fig, ax = plt.subplots(figsize=(6.2, 3.2))
    colors = [PALETTE[i % len(PALETTE)] for i in range(len(slices))]
    ax.pie(
        [v for _, v in slices],
        colors=colors,
        startangle=90,
        counterclock=False,
        wedgeprops={"width": 0.38, "edgecolor": "white", "linewidth": 1.5},
    )
    ax.set_aspect("equal")
    labels = [f"{n}  ·  {format_compact(v, symbol)}  ({v / total * 100:.0f}%)" for n, v in slices]
    ax.legend(
        ax.patches,
        labels,
        loc="center left",
        bbox_to_anchor=(1.0, 0.5),
        frameon=False,
        fontsize=8.5,
        labelcolor=INK,
    )
    return _png(fig)


def monthly_chart(periods: list[str], series: list[dict], symbol: str = "₹") -> bytes:
    """Stacked bars: spend per month, split by the biggest categories."""
    named = _collapse([(s["category"], sum(s["totals"])) for s in series], 5)
    keep = {n for n, _ in named if n != "Other"}
    rows = [(s["category"], s["totals"]) for s in series if s["category"] in keep]
    rest = [s["totals"] for s in series if s["category"] not in keep]
    if rest:
        rows.append(("Other", [sum(col) for col in zip(*rest, strict=True)]))

    fig, ax = plt.subplots(figsize=(6.6, 3.0))
    bottoms = [0.0] * len(periods)
    for i, (name, totals) in enumerate(rows):
        ax.bar(
            periods, totals, bottom=bottoms, label=name, color=PALETTE[i % len(PALETTE)], width=0.62
        )
        bottoms = [b + t for b, t in zip(bottoms, totals, strict=True)]
    _axis_money(ax, symbol)
    ax.tick_params(axis="x", rotation=0 if len(periods) <= 8 else 60)
    if len(periods) > 18:
        for label in ax.get_xticklabels()[::2]:
            label.set_visible(False)
    ax.legend(ncol=min(len(rows), 6), frameon=False, fontsize=8, loc="upper center",
              bbox_to_anchor=(0.5, -0.16))  # fmt: skip
    return _png(fig)


def trend_chart(points: list[dict], symbol: str = "₹", title_unit: str = "day") -> bytes:
    """Line chart of spend over time (daily points; weekly is used when the range is long)."""
    xs = [_short_date(p["period"]) for p in points]
    ys = [p["total"] for p in points]
    fig, ax = plt.subplots(figsize=(6.6, 2.8))
    idx = list(range(len(xs)))
    ax.plot(
        idx,
        ys,
        color=PALETTE[0],
        linewidth=1.6,
        marker="o" if len(xs) <= 31 else None,
        markersize=3,
    )
    ax.fill_between(idx, ys, color=PALETTE[0], alpha=0.10)
    step = max(1, len(xs) // 8)
    ax.set_xticks(idx[::step])
    ax.set_xticklabels(
        [xs[i] for i in idx[::step]],
        rotation=0 if len(xs) <= 8 else 30,
        ha="center" if len(xs) <= 8 else "right",
    )
    ax.set_xlim(-0.3, max(len(xs) - 1, 1) + 0.3)
    ax.set_ylim(bottom=0)
    ax.set_ylabel(f"Spend per {title_unit}")
    _axis_money(ax, symbol)
    return _png(fig)
