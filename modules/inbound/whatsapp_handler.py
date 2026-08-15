"""
WhatsApp handler (Twilio).

Exposes `process_whatsapp_message()` for incoming messages and
`build_twiml_reply()` for the Twilio webhook. Outbound media (listing
cards) is sent via the Twilio REST API when credentials are configured,
otherwise the reply falls back to plain text (demo mode).
"""
from __future__ import annotations

import logging
from typing import Any, Optional
from urllib.parse import parse_qsl

from core.config import settings
from core.security import sanitize_text
from modules.inbound.dialog_manager import dialog_manager

logger = logging.getLogger("omnicore.whatsapp")


def process_whatsapp_message(from_number: str, body: str, name: str = "") -> dict[str, Any]:
    session_id = f"wa:{from_number}"
    body = sanitize_text(body, max_len=500)
    reply = dialog_manager.handle(session_id, "whatsapp", body)
    if name:
        reply.setdefault("user_name", name)
    logger.info("WhatsApp from %s: %s", from_number, body[:80])
    return reply


def build_twiml_reply(reply: dict[str, Any]) -> str:
    """Render a TwiML <Response><Message> payload for the webhook."""
    try:
        from twilio.twiml.messaging_response import MessagingResponse, Message
    except ImportError:
        # Minimal TwiML fallback if twilio is not installed.
        text = reply.get("text", "").replace("&", "&amp;").replace("<", "&lt;")
        return f'<?xml version="1.0" encoding="UTF-8"?><Response><Message>{text}</Message></Response>'

    resp = MessagingResponse()
    msg = Message()
    msg.body(reply.get("text", ""))
    listings = reply.get("listings") or []
    for listing in listings[:5]:
        url = listing.get("image_url", "")
        if url:
            msg.media(url)
            break  # keep the message light
    resp.append(msg)
    return str(resp)


def send_whatsapp(to: str, text: str, media_url: Optional[str] = None) -> bool:
    """Send via Twilio REST API. Returns False in demo mode (no creds)."""
    if not settings.twilio_enabled:
        logger.info("[demo] would send WhatsApp to %s: %s", to, text[:80])
        return False
    try:
        from twilio.rest import Client

        client = Client(settings.TWILIO_ACCOUNT_SID, settings.TWILIO_AUTH_TOKEN)
        kwargs: dict[str, Any] = {"from_": f"whatsapp:{settings.TWILIO_WHATSAPP_NUMBER}"}
        if media_url:
            kwargs["media_url"] = [media_url]
        client.messages.create(to=f"whatsapp:{to}", body=text, **kwargs)
        return True
    except Exception as exc:  # noqa: BLE001
        logger.warning("Twilio send failed: %s", exc)
        return False


def handle_twilio_webhook(form_body: bytes) -> str:
    """Parse Twilio's x-www-form-urlencoded payload and return TwiML."""
    params = dict(parse_qsl(form_body.decode("utf-8")))
    from_number = params.get("From", "unknown").replace("whatsapp:", "")
    body = params.get("Body", "")
    reply = process_whatsapp_message(from_number=from_number, body=body)
    return build_twiml_reply(reply)
