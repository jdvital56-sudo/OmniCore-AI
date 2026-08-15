"""
FastAPI routes for Module 1 — Dubai market analysis.

Endpoints
    GET /api/market/analysis?area=Marina&property_type=apartment
    GET /api/property/comps?bedrooms=2&area=JLT&limit=8
    GET /api/trends?area=Downtown&months=6
    GET /api/market/areas
    GET /api/market/heatmap
    GET /api/market/latest?area=Marina
"""
from __future__ import annotations

import logging

from fastapi import APIRouter, HTTPException, Query

from core.security import sanitize_text
from modules.market_analysis.analyzer import analyzer, PROPERTY_TYPES
from modules.market_analysis.dld_client import dld_client, list_areas, normalize_area
from modules.market_analysis.visualizer import (
    deals_table,
    forecast_chart,
    market_heatmap,
    price_trend_chart,
)

logger = logging.getLogger("omnicore.market_api")
router = APIRouter(prefix="/api", tags=["market"])


def _require_area(area: str) -> str:
    area = sanitize_text(area, max_len=60)
    canonical = normalize_area(area)
    if canonical not in list_areas():
        raise HTTPException(
            status_code=404,
            detail=f"Unknown area '{area}'. Available: {', '.join(list_areas())}",
        )
    return canonical


def _require_property_type(prop: str) -> str:
    prop = (prop or "apartment").strip().lower()
    if prop not in PROPERTY_TYPES:
        raise HTTPException(
            status_code=400,
            detail=f"Invalid property_type '{prop}'. Allowed: {', '.join(PROPERTY_TYPES)}",
        )
    return prop


@router.get("/market/analysis")
def market_analysis(
    area: str = Query(..., description="Area, e.g. Marina, JLT, Downtown"),
    property_type: str = Query("apartment", description="apartment | villa"),
):
    canonical = _require_area(area)
    prop = _require_property_type(property_type)
    result = analyzer.analyze_area(canonical, prop)
    if not result.get("found"):
        raise HTTPException(status_code=404, detail=result["message"])
    result["chart"] = price_trend_chart(analyzer.monthly_series(
        dld_client.transactions(area=canonical, property_type=prop)
    ))
    result["forecast_chart"] = forecast_chart(result)
    result["deals"] = deals_table(result["top_deals"])
    return result


@router.get("/property/comps")
def property_comps(
    bedrooms: int = Query(2, ge=1, le=6, description="Number of bedrooms"),
    area: str = Query(..., description="Area, e.g. JLT"),
    limit: int = Query(8, ge=1, le=25),
):
    canonical = _require_area(area)
    result = analyzer.comps(bedrooms=bedrooms, area=canonical, limit=limit)
    if not result.get("found"):
        raise HTTPException(status_code=404, detail=result["message"])
    result["comparables"] = deals_table(result["comparables"])
    return result


@router.get("/trends")
def trends(
    area: str = Query(..., description="Area, e.g. Downtown"),
    months: int = Query(6, ge=1, le=24, description="Lookback period in months"),
):
    canonical = _require_area(area)
    result = analyzer.trends(area=canonical, months=months)
    if not result.get("found"):
        raise HTTPException(status_code=404, detail=f"No data for '{canonical}'.")
    result["chart"] = price_trend_chart(result["series"])
    return result


@router.get("/market/areas")
def market_areas():
    return {"areas": list_areas()}


@router.get("/market/heatmap")
def heatmap():
    return market_heatmap()


@router.get("/market/latest")
def latest_deals(
    area: str = Query("", description="Optional area filter"),
    limit: int = Query(10, ge=1, le=50),
):
    canonical = normalize_area(sanitize_text(area, max_len=60)) if area else None
    if canonical and canonical not in list_areas():
        raise HTTPException(status_code=404, detail=f"Unknown area '{area}'.")
    rows = dld_client.latest_deals(area=canonical, limit=limit)
    return {"deals": deals_table(rows)}
