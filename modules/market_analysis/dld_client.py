"""
DLD (Dubai Land Department) data client.

In production this connects to DLD / DXBinteract data feeds. Because
there is no stable public API with an open schema, the MVP ships with a
realistic, deterministic demo dataset (seeded) so the product can be
demonstrated to agencies immediately. Set `DLD_DEMO_FALLBACK=False` and
implement `_fetch_live()` to plug in a real feed — the rest of the
module does not change.
"""
from __future__ import annotations

import datetime as dt
import logging
import math
import random
from typing import Any, Optional

from core.config import settings
from core.memory import cache

logger = logging.getLogger("omnicore.dld")

AREA_ALIASES = {
    "marina": "Dubai Marina",
    "dubai marina": "Dubai Marina",
    "jlt": "Jumeirah Lake Towers",
    "jumeirah lake towers": "Jumeirah Lake Towers",
    "downtown": "Downtown Dubai",
    "palm": "Palm Jumeirah",
    "palm jumeirah": "Palm Jumeirah",
    "business bay": "Business Bay",
    "dubai hills": "Dubai Hills Estate",
    "jvc": "Jumeirah Village Circle",
    "al barsha": "Al Barsha",
    "deira": "Deira",
    "springs": "The Springs",
    "the springs": "The Springs",
}

# (base monthly rent AED per bedroom) + sale price per sqft (AED)
AREA_PROFILES: dict[str, dict[str, Any]] = {
    "Dubai Marina": {"mult": 1.00, "sale_psf": 1550, "apt_sqft": {1: 750, 2: 1180, 3: 1650, 4: 2100}},
    "Jumeirah Lake Towers": {"mult": 0.85, "sale_psf": 1200, "apt_sqft": {1: 700, 2: 980, 3: 1350, 4: 1750}},
    "Downtown Dubai": {"mult": 1.15, "sale_psf": 2000, "apt_sqft": {1: 850, 2: 1300, 3: 1800, 4: 2300}},
    "Palm Jumeirah": {"mult": 1.90, "sale_psf": 2600, "apt_sqft": {1: 900, 2: 1400, 3: 2000, 4: 2600}},
    "Business Bay": {"mult": 1.05, "sale_psf": 1400, "apt_sqft": {1: 720, 2: 1050, 3: 1450, 4: 1850}},
    "Dubai Hills Estate": {"mult": 0.90, "sale_psf": 1350, "apt_sqft": {1: 780, 2: 1150, 3: 1550, 4: 1950}},
    "Jumeirah Village Circle": {"mult": 0.70, "sale_psf": 950, "apt_sqft": {1: 620, 2: 900, 3: 1200, 4: 1500}},
    "Al Barsha": {"mult": 0.65, "sale_psf": 850, "apt_sqft": {1: 580, 2: 870, 3: 1150, 4: 1450}},
    "Deira": {"mult": 0.50, "sale_psf": 650, "apt_sqft": {1: 520, 2: 780, 3: 1050, 4: 1300}},
    "The Springs": {"mult": 0.95, "sale_psf": 1400, "apt_sqft": {1: 1100, 2: 1500, 3: 1900, 4: 2300}},
}

VILLA_BASE_RENT = {2: 12000, 3: 16000, 4: 20000, 5: 26000}
VILLA_SQFT = {2: 1800, 3: 2300, 4: 2800, 5: 3400}

MONTH_NAMES = {
    1: "Jan", 2: "Feb", 3: "Mar", 4: "Apr", 5: "May", 6: "Jun",
    7: "Jul", 8: "Aug", 9: "Sep", 10: "Oct", 11: "Nov", 12: "Dec",
}


def normalize_area(area: str) -> str:
    """Map user input to a canonical area name, else return the raw value."""
    key = area.strip().lower()
    return AREA_ALIASES.get(key, area.strip())


def list_areas() -> list[str]:
    return list(AREA_PROFILES.keys())


def _add_months(d: dt.date, n: int) -> dt.date:
    year = d.year + (d.month - 1 + n) // 12
    month = (d.month - 1 + n) % 12 + 1
    return dt.date(year, month, 1)


def generate_demo_data(seed: int = 42, months: int = 12) -> list[dict[str, Any]]:
    """Deterministic demo dataset simulating DLD transactions."""
    rng = random.Random(seed)
    rows: list[dict[str, Any]] = []
    today = dt.date.today()
    deal_seq = 0

    for area, profile in AREA_PROFILES.items():
        for prop_type in ("apartment", "villa"):
            for beds in (1, 2, 3, 4) if prop_type == "apartment" else (2, 3, 4, 5):
                for month_off in range(months, 0, -1):
                    ts = dt.datetime.combine(_add_months(today, -month_off), dt.time(12, 0))
                    # gentle uptrend + mild seasonality + noise
                    trend = 1 + 0.0045 * month_off + 0.02 * math.sin(month_off / 6)
                    for _ in range(rng.randint(1, 4)):
                        deal_seq += 1
                        noise = 1 + rng.uniform(-0.18, 0.18)
                        if prop_type == "apartment":
                            base_rent = {1: 6500, 2: 9200, 3: 12800, 4: 17000}[beds] * profile["mult"]
                            sqft = profile["apt_sqft"][beds]
                            rent_monthly = round(base_rent * trend * noise)
                            sale_price = round(profile["sale_psf"] * sqft * trend * noise, -3)
                        else:
                            base_rent = VILLA_BASE_RENT[beds] * (profile["mult"] + 0.4)
                            sqft = VILLA_SQFT[beds]
                            rent_monthly = round(base_rent * trend * noise)
                            sale_price = round(profile["sale_psf"] * sqft * trend * noise, -3)

                        rows.append({
                            "id": f"DLD-{deal_seq:05d}",
                            "date": ts,
                            "area": area,
                            "property_type": prop_type,
                            "bedrooms": beds,
                            "sqft": sqft,
                            "rent_monthly_aed": rent_monthly,
                            "sale_price_aed": sale_price,
                            "deal_type": rng.choice(["rental", "rental", "rental", "sale"]),
                        })
    return rows


class DLDClient:
    """Client that returns DLD transactions, cached for 24h."""

    def __init__(self) -> None:
        self._cache = cache
        self._demo: Optional[list[dict[str, Any]]] = None

    # -- public API ---------------------------------------------------

    def transactions(
        self,
        area: Optional[str] = None,
        property_type: Optional[str] = None,
        bedrooms: Optional[int] = None,
        months: int = 12,
        deal_type: Optional[str] = None,
    ) -> list[dict[str, Any]]:
        rows = self._load()
        area = normalize_area(area) if area else None
        prop = property_type.lower() if property_type else None

        cutoff = _add_months(dt.date.today(), -months)
        filtered = []
        for row in rows:
            if area and row["area"] != area:
                continue
            if prop and row["property_type"] != prop:
                continue
            if bedrooms and row["bedrooms"] != bedrooms:
                continue
            if deal_type and row["deal_type"] != deal_type:
                continue
            if row["date"].date() < cutoff:
                continue
            filtered.append(row)
        return filtered

    def latest_deals(self, area: Optional[str] = None, limit: int = 10) -> list[dict[str, Any]]:
        rows = self.transactions(area=area)
        rows.sort(key=lambda r: r["date"], reverse=True)
        return rows[:limit]

    def ping(self) -> dict[str, Any]:
        """Health probe for the data source."""
        n = len(self._load())
        return {"source": "demo" if settings.DLD_DEMO_FALLBACK else "dld",
                "transactions": n}

    # -- internals ----------------------------------------------------

    def _load(self) -> list[dict[str, Any]]:
        if not settings.DLD_DEMO_FALLBACK:
            live = self._fetch_live()
            if live:
                return live
        if self._demo is None:
            key = "dld:demo:12m"
            cached = self._cache.get(key)
            if cached is None:
                self._demo = generate_demo_data()
                self._cache.set(key, self._demo, ttl=settings.MARKET_CACHE_TTL_SECONDS)
            else:
                self._demo = cached
        return self._demo

    def _fetch_live(self) -> Optional[list[dict[str, Any]]]:
        """
        Query the Property Comps Dubai API (real DLD transactions, 1M+
        records). Falls back to demo data when the API is unreachable
        (e.g. geo-blocked or offline). Enable via DLD_DEMO_FALLBACK=False.
        """
        try:
            import httpx

            rows: list[dict[str, Any]] = []
            for area in AREA_PROFILES:
                resp = httpx.get(
                    "https://property-dxb.nwc-advisory.com/v1/comps",
                    params={"area_name": area, "months": 12, "radius_km": 1, "limit": 50},
                    timeout=10,
                )
                if resp.status_code != 200:
                    continue
                for i, r in enumerate(resp.json().get("results", [])):
                    price = (r.get("price") or r.get("sale_price")
                             or r.get("resale_price") or 0)
                    date = r.get("date") or r.get("sale_date") or ""
                    try:
                        parsed = dt.datetime.fromisoformat(str(date)[:10])
                    except ValueError:
                        parsed = dt.datetime.now()
                    rows.append({
                        "id": f"NWC-{area[:3].upper()}-{i:04d}",
                        "date": parsed,
                        "area": area,
                        "property_type": str(r.get("property_type") or r.get("flat_type") or "apartment").lower(),
                        "bedrooms": 0,  # not exposed by the API
                        "sqft": r.get("gross_sqft") or r.get("floor_area_sqm") or 0,
                        "rent_monthly_aed": 0,
                        "sale_price_aed": int(price),
                        "deal_type": "sale",
                    })
            if rows:
                logger.info("Loaded %d live DLD transactions from Property Comps API", len(rows))
                return rows
            logger.warning("Property Comps API returned no rows")
            return None
        except Exception as exc:  # noqa: BLE001
            logger.warning("Live DLD feed unreachable (%s), using demo data", exc)
            return None


dld_client = DLDClient()
