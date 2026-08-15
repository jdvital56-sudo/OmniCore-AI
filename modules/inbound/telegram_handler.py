"""
Telegram bot handler (python-telegram-bot v20).

The bot runs the same dialog manager as WhatsApp. Two ways to run:

  * Webhook mode (used by the FastAPI app): POST updates to
    /api/telegram/webhook and call `handle_telegram_update(update)`.
  * Polling mode (CLI): `python -m modules.inbound.telegram_handler`.

When TELEGRAM_BOT_TOKEN is not set, the module is inert and messages can
still be exercised through the CLI/demo scripts.
"""
from __future__ import annotations

import asyncio
import logging
from typing import Any, Optional

from core.config import settings
from core.security import sanitize_text
from modules.inbound.dialog_manager import dialog_manager

logger = logging.getLogger("omnicore.telegram")


def is_configured() -> bool:
    return bool(settings.TELEGRAM_BOT_TOKEN)


def handle_telegram_update(update: dict[str, Any]) -> Optional[str]:
    """
    Process one Telegram Update dict. Returns the bot reply text, or None
    for non-message updates. Works with or without the token configured.
    """
    if not is_configured():
        logger.info("[demo] telegram update received (bot not configured): %s", str(update)[:100])
        return None

    message = update.get("message") or update.get("edited_message")
    if not message:
        return None
    chat = message.get("chat", {})
    chat_id = chat.get("id")
    text = sanitize_text(message.get("text") or "", max_len=500)
    name = message.get("from", {}).get("first_name", "")

    session_id = f"tg:{chat_id}"
    reply = dialog_manager.handle(session_id, "telegram", text)
    _schedule_send(chat_id, reply.get("text", ""), listings=reply.get("listings") or [])
    return reply.get("text")


def _schedule_send(chat_id: int, text: str, listings: list[dict[str, Any]]) -> None:
    """Send reply (with optional image previews) asynchronously."""
    try:
        loop = asyncio.new_event_loop()
        asyncio.set_event_loop(loop)
        loop.run_until_complete(_send_async(chat_id, text, listings))
        loop.close()
    except Exception as exc:  # noqa: BLE001
        logger.warning("Telegram send failed: %s", exc)


async def _send_async(chat_id: int, text: str, listings: list[dict[str, Any]]) -> None:
    if not is_configured():
        logger.info("[demo] would send Telegram to %s: %s", chat_id, text[:80])
        return
    try:
        from telegram import Bot
        from telegram.request import HTTPXRequest

        req = HTTPXRequest(connection_pool_size=8)
        bot = Bot(token=settings.TELEGRAM_BOT_TOKEN, request=req)
        await bot.send_message(chat_id=chat_id, text=text)
        # For the MVP, images are previewed in the agent dashboard; sending
        # photo bytes over Telegram requires fetching the SVG - left out.
    except Exception as exc:  # noqa: BLE001
        logger.warning("Telegram send failed: %s", exc)


def run_polling() -> None:
    """CLI entry point: start the bot with long-polling."""
    if not is_configured():
        logger.error("TELEGRAM_BOT_TOKEN is not set. Configure it in .env to run polling.")
        return
    from telegram.ext import Application, MessageHandler, filters

    async def echo(update, context):
        handle_telegram_update(update.to_dict())

    app = Application.builder().token(settings.TELEGRAM_BOT_TOKEN).build()
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, echo))
    logger.info("Telegram bot polling started")
    app.run_polling()


if __name__ == "__main__":
    run_polling()
