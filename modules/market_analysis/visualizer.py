"""
Visualization helpers: produce Chart.js-ready JSON for the React UI and
(optionally) static PNG charts via matplotlib. No chart rendering is
required on the server for the MVP — the web UI renders with Chart.js.
"""
from __future__ import annotations

import logging
import statistics
from typing import Any

from modules.market_analysis.dld_client import AREA_PROFILES, dld_client

logger = logging.getLogger("omnicore.visualizer")

# 5-level heat scale: cheap -> expensive (AED monthly rent, 2BR apartment)
HEAT_LEVELS = ["#1f7a33", "#5aa53a", "#e0b83b", "#e07a2f", "#c62828"]
HEAT_LABELS = ["affordable", "below average", "average", "premium", "luxury"]


def price_trend_chart(series: list[dict[str, Any]]) -> dict[str, Any]:
    """Line chart of median price per month (Chart.js format)."""
    labels = [s["label"] for s in series]
    medians = [s["median_price"] for s in series]
    avgs = [s["avg_price"] for s in series]
    counts = [s["count"] for s in series]
    return {
        "type": "line",
        "labels": labels,
        "datasets": [
            {
                "label": "Median price (AED)",
                "data": medians,
                "borderColor": "#1e88e5",
                "backgroundColor": "rgba(30,136,229,0.12)",
                "fill": True,
                "tension": 0.3,
            },
            {
                "label": "Average price (AED)",
                "data": avgs,
                "borderColor": "#8e24aa",
                "borderDash": [6, 4],
                "fill": False,
                "tension": 0.3,
            },
        ],
        "tooltip_counts": counts,
    }


def forecast_chart(analysis: dict[str, Any]) -> dict[str, Any]:
    """Bar chart: current median vs forecasted next-month median."""
    f = analysis.get("forecast", {})
    current = analysis.get("median_price", 0)
    return {
        "type": "bar",
        "labels": ["Current median", "Next month (forecast)"],
        "datasets": [{
            "label": "AED",
            "data": [current, f.get("next_month_price", 0)],
            "backgroundColor": ["#1e88e5", "#43a047"],
        }],
        "direction": f.get("direction", "up"),
        "change_percent": f.get("change_percent", 0),
    }


def deals_table(rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Recent deals as a flat table for the UI."""
    out = []
    for r in rows:
        d = r.get("date")
        if hasattr(d, "isoformat"):
            d = d.isoformat()
        out.append({
            "id": r.get("id"),
            "date": str(d or "")[:10],
            "area": r.get("area"),
            "type": r.get("property_type"),
            "bedrooms": r.get("bedrooms"),
            "sqft": r.get("sqft"),
            "price": r.get("rent_monthly_aed") or r.get("sale_price_aed"),
            "deal": r.get("deal_type"),
        })
    return out


def market_heatmap() -> dict[str, Any]:
    """
    Median 2BR apartment rent per area with a color-coded price level.
    Used to render the price-map of Dubai districts.
    """
    results = []
    for area in AREA_PROFILES:
        rows = dld_client.transactions(area=area, property_type="apartment", bedrooms=2)
        if not rows:
            continue
        prices = [r["rent_monthly_aed"] for r in rows]
        results.append({"area": area, "median_price": round(statistics.median(prices), 2)})

    if not results:
        return {"areas": [], "levels": HEAT_LEVELS}

    prices = sorted(r["median_price"] for r in results)
    q = {i: prices[min(i * (len(prices) - 1) // 4, len(prices) - 1)] for i in range(5)}

    def level(p):
        for i in range(4, -1, -1):
            if p >= q[i]:
                return i
        return 0

    areas = []
    for r in results:
        lvl = level(r["median_price"])
        areas.append({
            "area": r["area"],
            "median_price": r["median_price"],
            "level": lvl,
            "level_label": HEAT_LABELS[lvl],
            "color": HEAT_LEVELS[lvl],
        })
    areas.sort(key=lambda a: a["median_price"], reverse=True)
    return {"areas": areas, "levels": HEAT_LEVELS}


def save_png(series: list[dict[str, Any]], path: str = "price_trend.png") -> str:
    """
    Optional matplotlib PNG export. Returns the written path or '' when
    matplotlib is not installed (the web UI renders charts instead).
    """
    try:
        import matplotlib

        matplotlib.use("Agg")
        import matplotlib.pyplot as plt

        labels = [s["label"] for s in series]
        medians = [s["median_price"] for s in series]
        plt.figure(figsize=(10, 5))
        plt.plot(labels, medians, marker="o", color="#1e88e5")
        plt.title("Median price trend")
        plt.ylabel("AED")
        plt.xticks(rotation=45)
        plt.grid(True, alpha=0.3)
        plt.tight_layout()
        plt.savefig(path)
        plt.close()
        logger.info("PNG chart written to %s", path)
        return path
    except Exception as exc:  # noqa: BLE001
        logger.info("matplotlib not available (%s) - skipping PNG export", exc)
        return ""
