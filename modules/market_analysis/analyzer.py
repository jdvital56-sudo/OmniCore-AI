"""
Market analysis logic: medians, ranges, deal counts, monthly trends and a
simple next-month price forecast. Pure-Python (stdlib) so it runs anywhere;
`pandas` is used when available for convenience in larger reports.
"""
from __future__ import annotations

import logging
import math
import statistics
from typing import Any, Optional

from modules.market_analysis.dld_client import dld_client, normalize_area

logger = logging.getLogger("omnicore.analyzer")

PROPERTY_TYPES = ("apartment", "villa")


class MarketAnalyzer:
    """Computes market analytics from DLD transactions."""

    def __init__(self, client=None):
        self.client = client or dld_client

    # ------------------------------------------------------------------
    # area analysis
    # ------------------------------------------------------------------
    def analyze_area(self, area: str, property_type: str = "apartment") -> dict[str, Any]:
        canonical = normalize_area(area)
        prop = property_type.lower()
        rows = self.client.transactions(area=canonical, property_type=prop)

        if not rows:
            return {
                "area": canonical,
                "property_type": prop,
                "found": False,
                "message": f"No data for '{canonical}' ({prop}). Check the area name.",
            }

        rental = [r for r in rows if r["deal_type"] == "rental"]
        prices = [r["rent_monthly_aed"] for r in rental] or [r["sale_price_aed"] for r in rows]

        monthly = self.monthly_series(rows)
        medians = [m["median_price"] for m in monthly if m["count"] > 0]
        forecast = self._forecast(medians)

        return {
            "area": canonical,
            "property_type": prop,
            "found": True,
            "deal_count": len(rows),
            "median_price": round(statistics.median(prices), 2),
            "avg_price": round(statistics.fmean(prices), 2) if prices else 0,
            "min_price": min(prices),
            "max_price": max(prices),
            "forecast": {
                "next_month_price": forecast,
                "change_percent": round(
                    ((forecast - statistics.median(prices)) / statistics.median(prices)) * 100, 2
                ) if medians and statistics.median(prices) else 0.0,
                "direction": "up" if forecast >= statistics.median(prices) else "down",
                "note": "Forecast is a linear extrapolation of the last 12 monthly medians.",
            },
            "top_deals": sorted(
                [self._to_api_deal(r) for r in rows],
                key=lambda d: d["date"],
                reverse=True,
            )[:5],
        }

    # ------------------------------------------------------------------
    # comparables (comps)
    # ------------------------------------------------------------------
    def comps(self, bedrooms: int, area: str, limit: int = 8) -> dict[str, Any]:
        canonical = normalize_area(area)
        rows = self.client.transactions(area=canonical, bedrooms=bedrooms)

        if not rows:
            return {
                "area": canonical,
                "bedrooms": bedrooms,
                "found": False,
                "message": f"No comparable transactions for {bedrooms}-bed {canonical}.",
            }

        prices = [r["rent_monthly_aed"] for r in rows]
        median = statistics.median(prices)

        def distance(r):
            return abs(r["rent_monthly_aed"] - median)

        closest = sorted(rows, key=distance)[:limit]
        return {
            "area": canonical,
            "bedrooms": bedrooms,
            "found": True,
            "median_price": round(median, 2),
            "min_price": min(prices),
            "max_price": max(prices),
            "count": len(rows),
            "comparables": [self._to_api_deal(r) for r in sorted(closest, key=lambda r: r["date"], reverse=True)],
        }

    # ------------------------------------------------------------------
    # trends
    # ------------------------------------------------------------------
    def trends(self, area: str, months: int = 6) -> dict[str, Any]:
        canonical = normalize_area(area)
        months = max(1, min(int(months), 24))
        rows = self.client.transactions(area=canonical, months=months)
        series = self.monthly_series(rows)
        return {
            "area": canonical,
            "months": months,
            "found": len(rows) > 0,
            "series": series,
        }

    def monthly_series(self, rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
        """Group transactions by month; returns label, median, avg, count."""
        buckets: dict[str, list[float]] = {}
        order: list[str] = []
        for r in rows:
            key = r["date"].strftime("%Y-%m")
            price = r["rent_monthly_aed"] if r["deal_type"] == "rental" else r["sale_price_aed"]
            if key not in buckets:
                buckets[key] = []
                order.append(key)
            buckets[key].append(price)

        series = []
        for key in order:
            vals = buckets[key]
            series.append({
                "month": key,
                "label": self._month_label(key),
                "median_price": round(statistics.median(vals), 2),
                "avg_price": round(statistics.fmean(vals), 2) if vals else 0,
                "count": len(vals),
            })
        series.sort(key=lambda s: s["month"])
        return series

    # ------------------------------------------------------------------
    # helpers
    # ------------------------------------------------------------------
    @staticmethod
    def _month_label(key: str) -> str:
        try:
            y, m = key.split("-")
            from modules.market_analysis.dld_client import MONTH_NAMES
            return f"{MONTH_NAMES[int(m)]} {y}"
        except Exception:  # noqa: BLE001
            return key

    @staticmethod
    def _forecast(values: list[float]) -> float:
        """Next value via simple linear regression y = a + b*x."""
        n = len(values)
        if n == 0:
            return 0.0
        if n == 1:
            return values[0]
        xs = list(range(n))
        x_mean = statistics.fmean(xs)
        y_mean = statistics.fmean(values)
        cov = sum((x - x_mean) * (y - y_mean) for x, y in zip(xs, values))
        var = sum((x - x_mean) ** 2 for x in xs)
        b = cov / var if var else 0.0
        a = y_mean - b * x_mean
        return round(a + b * n, 2)

    @staticmethod
    def _to_api_deal(r: dict[str, Any]) -> dict[str, Any]:
        return {
            "id": r["id"],
            "date": r["date"].isoformat(),
            "area": r["area"],
            "property_type": r["property_type"],
            "bedrooms": r["bedrooms"],
            "sqft": r["sqft"],
            "rent_monthly_aed": r["rent_monthly_aed"],
            "sale_price_aed": r["sale_price_aed"],
            "deal_type": r["deal_type"],
        }


analyzer = MarketAnalyzer()
