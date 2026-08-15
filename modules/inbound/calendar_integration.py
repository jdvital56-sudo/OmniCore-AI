"""
Calendly integration: generates a booking link (with prefill) for
qualified leads and optionally creates a booking event via the Calendly
API when an API key is configured.

Without an API key the link still works (Calendly public event URL from
settings) — perfect for the MVP demo.
"""
from __future__ import annotations

import logging
from typing import Any, Optional
from urllib.parse import urlencode, urlparse, urlunparse

from core.config import settings

logger = logging.getLogger("omnicore.calendly")


def booking_link(lead: dict[str, Any] | None = None,
                 area: Optional[str] = None,
                 budget: Optional[float] = None,
                 name: str = "") -> str:
    """
    Build a Calendly scheduling URL. When a real Calendly API key is set,
    an event is created server-side; otherwise the public event URL from
    settings is used with query prefill.
    """
    lead = lead or {}
    event_url = settings.CALENDLY_EVENT_URL

    if settings.calendly_enabled:
        try:
            created = _create_calendly_event(lead=lead, area=area, budget=budget, name=name)
            if created:
                return created
        except Exception as exc:  # noqa: BLE001
            logger.warning("Calendly API booking failed (%s) - using public link", exc)

    prefill = {
        "name": name or lead.get("name") or "Property prospect",
        "a1": f"Area: {area or '-'}",
        "a2": f"Budget: {int(budget):,} AED" if budget else "Budget: -",
        "a3": f"Bedrooms: {lead.get('bedrooms') or '-'}",
        "a4": f"Move-in: {lead.get('move_in_date') or '-'}",
    }
    return _append_query(event_url, prefill)


def _create_calendly_event(lead: dict[str, Any], area: Optional[str],
                           budget: Optional[float], name: str) -> Optional[str]:
    """Create an invitee via Calendly API v2 (scheduling link)."""
    import httpx

    headers = {
        "Authorization": f"Bearer {settings.CALENDLY_API_KEY}",
        "Content-Type": "application/json",
    }
    resp = httpx.post(
        "https://api.calendly.com/scheduling_links",
        headers=headers,
        timeout=10,
        json={
            "max_event_count": 1,
            "owner": settings.CALENDLY_EVENT_URL,
            "owner_type": "EventType",
        },
    )
    if resp.status_code in (200, 201):
        data = resp.json()
        link = (data.get("resource") or {}).get("booking_url")
        if link:
            return link
    logger.warning("Calendly scheduling link response: %s", resp.status_code)
    return None


def _append_query(url: str, params: dict[str, Any]) -> str:
    parsed = urlparse(url)
    existing = dict(__import__("urllib.parse", fromlist=["parse_qs"]).parse_qsl(parsed.query))
    existing.update({k: str(v) for k, v in params.items()})
    return urlunparse(parsed._replace(query=urlencode(existing)))
