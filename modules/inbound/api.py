"""
FastAPI routes for Module 2 — inbound leads.

Endpoints
    POST /api/whatsapp/webhook        Twilio webhook (form) -> TwiML
    POST /api/telegram/webhook        Telegram Update JSON
    POST /api/chat/test               Bot simulator for the dashboard/CLI
    GET  /api/leads                   Lead list for agents
    GET  /api/notifications           Agent notifications (hot leads)
    GET  /api/static/listings/{id}.svg  Generated listing card image
"""
from __future__ import annotations

import logging
from typing import Optional

from fastapi import APIRouter, HTTPException, Query, Request, Response

from core.security import sanitize_text
from modules.inbound import storage
from modules.inbound.dialog_manager import dialog_manager
from modules.inbound.listings import listing_by_id, listing_svg
from modules.inbound.whatsapp_handler import handle_twilio_webhook, process_whatsapp_message

logger = logging.getLogger("omnicore.inbound_api")
router = APIRouter(prefix="/api", tags=["inbound"])


@router.post("/whatsapp/webhook")
async def whatsapp_webhook(request: Request):
    body = await request.body()
    twiml = handle_twilio_webhook(body)
    return Response(content=twiml, media_type="application/xml")


@router.post("/telegram/webhook")
async def telegram_webhook(request: Request):
    try:
        update = await request.json()
    except Exception:  # noqa: BLE001
        raise HTTPException(status_code=400, detail="Invalid JSON body")
    from modules.inbound.telegram_handler import handle_telegram_update
    handle_telegram_update(update)
    return {"ok": True}


@router.post("/chat/test")
def chat_test(body: dict):
    """Bot simulator used by the agent dashboard and demo scripts."""
    session_id = sanitize_text(str(body.get("session_id") or "demo"), max_len=60)
    channel = sanitize_text(str(body.get("channel") or "demo"), max_len=20)
    text = sanitize_text(str(body.get("text") or ""), max_len=500)
    if not text:
        raise HTTPException(status_code=400, detail="text is required")
    reply = dialog_manager.handle(session_id, channel, text)
    return reply


@router.get("/chat/start")
def chat_start(session_id: str = Query("demo")):
    reply = dialog_manager.start(
        f"web:{sanitize_text(session_id, 60)}", "web",
        name="Prospect", lang="en")
    return reply


@router.get("/leads")
def leads(limit: int = Query(50, ge=1, le=200)):
    return {"leads": storage.list_leads(limit=limit)}


@router.get("/notifications")
def notifications(unread_only: bool = Query(False)):
    return {"notifications": storage.list_notifications(unread_only=unread_only)}


@router.get("/static/listings/{listing_id}.svg")
def listing_card(listing_id: str):
    listing = listing_by_id(listing_id)
    if not listing:
        raise HTTPException(status_code=404, detail="Listing not found")
    return Response(content=listing_svg(listing), media_type="image/svg+xml")
