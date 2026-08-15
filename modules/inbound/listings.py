"""
Rental listings for the chat bot. Builds on the same DLD demo dataset as
Module 1 so both modules stay consistent. Returns 3-5 options filtered
by budget, bedroom count and area, plus human-readable text and a
generated SVG card image (used by the agent dashboard / chat preview).
"""
from __future__ import annotations

import io
from typing import Any, Optional

from modules.market_analysis.dld_client import dld_client, normalize_area

BUDGET_SLACK = 1.25  # allow listings up to 25% above budget


def find_listings(
    area: Optional[str],
    bedrooms: Optional[int],
    budget: Optional[float],
    limit: int = 5,
) -> list[dict[str, Any]]:
    area_filtered = dld_client.transactions(area=area, property_type="apartment",
                                            bedrooms=bedrooms, deal_type="rental") \
        if area else dld_client.transactions(property_type="apartment", deal_type="rental")

    if not area_filtered:
        area_filtered = dld_client.transactions(property_type="apartment", deal_type="rental")

    if budget:
        in_budget = [r for r in area_filtered if r["rent_monthly_aed"] <= budget * BUDGET_SLACK]
        pool = in_budget or area_filtered
    else:
        pool = area_filtered

    if bedrooms:
        pool = sorted(pool, key=lambda r: abs(r["bedrooms"] - bedrooms))
    else:
        pool = sorted(pool, key=lambda r: r["date"], reverse=True)

    # dedupe by id, keep 3-5 most relevant
    seen: set[str] = set()
    picks: list[dict[str, Any]] = []
    for r in pool:
        if r["id"] in seen:
            continue
        seen.add(r["id"])
        picks.append(_presentation(r))
        if len(picks) >= limit:
            break
    return picks


def listing_text(l: dict[str, Any]) -> str:
    return (
        f"{l['area']} | {l['bedrooms']}BR | {l['property_type'].title()} | {l['sqft']} sqft\n"
        f"AED {l['rent_monthly_aed']:,}/mo"
    )


def _presentation(r: dict[str, Any]) -> dict[str, Any]:
    return {
        "id": r["id"],
        "area": r["area"],
        "property_type": r["property_type"],
        "bedrooms": r["bedrooms"],
        "sqft": r["sqft"],
        "rent_monthly_aed": r["rent_monthly_aed"],
        "summary": listing_text({
            "area": r["area"], "bedrooms": r["bedrooms"],
            "property_type": r["property_type"], "sqft": r["sqft"],
            "rent_monthly_aed": r["rent_monthly_aed"],
        }),
        "image_url": f"/api/static/listings/{r['id']}.svg",
    }


def listing_by_id(rid: str) -> Optional[dict[str, Any]]:
    """Resolve a listing id to its demo transaction (for SVG rendering)."""
    for row in dld_client.transactions(months=24):
        if row["id"] == rid:
            return _presentation(row)
    return None


def listing_svg(l: dict[str, Any]) -> bytes:
    """Tiny SVG card image generated on the fly (no external assets)."""
    svg = f"""<svg xmlns="http://www.w3.org/2000/svg" width="500" height="280">
  <defs>
    <linearGradient id="g" x1="0" y1="0" x2="1" y2="1">
      <stop offset="0%" stop-color="#0f2027"/>
      <stop offset="100%" stop-color="#2c5364"/>
    </linearGradient>
  </defs>
  <rect width="500" height="280" fill="url(#g)"/>
  <rect x="0" y="190" width="500" height="90" fill="rgba(0,0,0,0.35)"/>
  <text x="24" y="48" font-family="Arial" font-size="26" fill="#ffffff">{l['area']}</text>
  <text x="24" y="90" font-family="Arial" font-size="18" fill="#a5d8ff">{l['bedrooms']} BR - {l['property_type'].title()}</text>
  <text x="24" y="120" font-family="Arial" font-size="16" fill="#dddddd">{l['sqft']} sqft</text>
  <text x="24" y="228" font-family="Arial" font-size="28" font-weight="bold" fill="#69db7c">AED {l['rent_monthly_aed']:,}/mo</text>
  <text x="24" y="262" font-family="Arial" font-size="13" fill="#cccccc">{l['id']} - OmniCore-AI listing</text>
</svg>"""
    return io.BytesIO(svg.encode("utf-8")).getvalue()
