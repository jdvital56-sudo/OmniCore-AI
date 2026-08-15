"""
Security & operational utilities: logging setup, request logging,
input sanitization and lightweight content guardrails.
"""
from __future__ import annotations

import logging
import re
import time
import uuid
from typing import Any, Callable

from core.config import settings

_REQUEST_ID_ATTR = "_omnicore_request_id"


def setup_logging() -> None:
    logging.basicConfig(
        level=getattr(logging, settings.LOG_LEVEL.upper(), logging.INFO),
        format="%(asctime)s | %(levelname)-7s | %(name)s | %(message)s",
    )
    logging.getLogger("uvicorn.access").setLevel(logging.WARNING)


def new_request_id() -> str:
    return uuid.uuid4().hex[:12]


class RequestLogger:
    """Small middleware-compatible logger for FastAPI."""

    def __init__(self, app: Any):
        self.app = app
        self.logger = logging.getLogger("omnicore.request")

    async def __call__(self, scope: Any, receive: Callable, send: Callable) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return

        request_id = new_request_id()
        start = time.time()
        path = scope.get("path", "")
        method = scope.get("method", "")

        async def wrapped_send(message: dict[str, Any]) -> None:
            if message["type"] == "http.response.start":
                status = message["status"]
                self.logger.info(
                    "req_id=%s %s %s -> %s (%.1fms)",
                    request_id, method, path, status, (time.time() - start) * 1000,
                )
            await send(message)

        await self.app(scope, receive, wrapped_send)


# --------------------------------------------------------------------------
# Input sanitization
# --------------------------------------------------------------------------

_SCRIPT_TAG = re.compile(r"<\s*/?\s*(script|iframe|object|embed|style)[^>]*>", re.IGNORECASE)
_INJECTION_WORDS = re.compile(
    r"\b(SELECT|INSERT|UPDATE|DELETE|DROP|UNION|--)\b", re.IGNORECASE
)
_EMOJI = re.compile(
    "[\U0001F000-\U0001FAFF\U00002600-\U000027BF\uFE0F\u200D]", re.UNICODE
)


def sanitize_text(text: str, max_len: int = 500) -> str:
    """Strip script tags, control chars and cap length."""
    if not text:
        return ""
    text = _SCRIPT_TAG.sub("", text)
    text = re.sub(r"[\x00-\x08\x0b\x0c\x0e-\x1f]", "", text)
    text = _EMOJI.sub("", text)
    return text.strip()[:max_len]


def looks_suspicious(text: str) -> bool:
    """Heuristic guardrail: flag obvious injection attempts."""
    if not text:
        return False
    return bool(_SCRIPT_TAG.search(text)) or bool(_INJECTION_WORDS.search(text))


def guardrail_ok(text: str) -> bool:
    """True when the input is safe to process/store."""
    return not looks_suspicious(text)


# --------------------------------------------------------------------------
# Structured error helper (used across the API)
# --------------------------------------------------------------------------

class APIError(Exception):
    def __init__(self, message: str, status_code: int = 400, details: dict | None = None):
        super().__init__(message)
        self.message = message
        self.status_code = status_code
        self.details = details or {}
