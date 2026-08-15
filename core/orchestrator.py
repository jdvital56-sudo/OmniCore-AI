"""
Orchestrator: routes incoming intents to the right module/agent.

For the MVP this is intentionally thin — it exposes a unified entry
point (`handle`) that the inbound chat handlers and future modules use.
"""
from __future__ import annotations

import logging
from typing import Any, Optional

from core.ai_engine import ai_engine
from core.memory import vector_memory

logger = logging.getLogger("omnicore.orchestrator")

INTENTS = ("market_analysis", "lead_qualification", "help", "unknown")


def classify_intent(text: str) -> str:
    """Lightweight rule-based intent detection (no LLM needed)."""
    t = text.lower()
    if any(k in t for k in ("price", "median", "trend", "market", "comps",
                            "цена", "рынок", "средняя цена", "سعر", "سوق")):
        return "market_analysis"
    if any(k in t for k in ("rent", "apartment", "villa", "budget", "move",
                            "аренд", "квартир", "сдаёт", "бюджет",
                            "إيجار", "شقة", "فيلا")):
        return "lead_qualification"
    if any(k in t for k in ("help", "помощь", "مساعدة")):
        return "help"
    return "unknown"


def handle(text: str, context: Optional[dict] = None) -> dict[str, Any]:
    """Unified orchestrator entry point used by chat handlers."""
    context = context or {}
    intent = classify_intent(text)

    # Try to enrich with conversational memory when an LLM is available.
    memory_hint = ""
    if ai_engine.enabled:
        results = vector_memory.search(text, top_k=1)
        if results:
            memory_hint = results[0]["text"][:200]

    return {
        "intent": intent,
        "text": text,
        "memory_hint": memory_hint,
        "llm_enabled": ai_engine.enabled,
    }
