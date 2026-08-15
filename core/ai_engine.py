"""
AI engine: Ollama + OpenAI-compatible LLM clients.

The MVP works fully WITHOUT any LLM: every caller falls back to
rule-based logic when the engine is not configured. To enable AI
responses, set your own credentials via USER_LLM_* env variables
(see .env.example) or start a local Ollama server.
"""
from __future__ import annotations

import logging
from typing import Any, Optional

from core.config import settings

logger = logging.getLogger("omnicore.ai")


class OpenAIEngine:
    """OpenAI-compatible chat client (works with any /v1 endpoint)."""

    def __init__(self, api_key: str, base_url: str, model: str):
        self.api_key = api_key
        self.base_url = base_url.rstrip("/")
        self.model = model

    @property
    def available(self) -> bool:
        return bool(self.api_key)

    def chat(self, messages: list[dict[str, str]], temperature: float = 0.3, max_tokens: int = 600) -> Optional[str]:
        if not self.available:
            return None
        try:
            import openai

            client = openai.OpenAI(api_key=self.api_key, base_url=self.base_url)
            response = client.chat.completions.create(
                model=self.model,
                messages=messages,
                temperature=temperature,
                max_tokens=max_tokens,
            )
            return response.choices[0].message.content
        except Exception as exc:  # noqa: BLE001
            logger.warning("OpenAI request failed: %s", exc)
            return None


class OllamaEngine:
    """Local Ollama client (kept lightweight, requests-based)."""

    def __init__(self, url: str, model: str):
        self.url = url.rstrip("/")
        self.model = model

    def is_running(self) -> bool:
        try:
            import httpx

            resp = httpx.get(f"{self.url}/api/tags", timeout=2)
            return resp.status_code == 200
        except Exception:  # noqa: BLE001
            return False

    def chat(self, messages: list[dict[str, str]], temperature: float = 0.3) -> Optional[str]:
        try:
            import httpx

            payload = {
                "model": self.model,
                "messages": messages,
                "options": {"temperature": temperature},
                "stream": False,
            }
            resp = httpx.post(f"{self.url}/api/chat", json=payload, timeout=30)
            resp.raise_for_status()
            return resp.json().get("message", {}).get("content")
        except Exception as exc:  # noqa: BLE001
            logger.warning("Ollama request failed: %s", exc)
            return None


class AIEngine:
    """Unified engine: prefers Ollama (if running) or OpenAI, or None."""

    def __init__(self) -> None:
        self._ollama = OllamaEngine(settings.OLLAMA_URL, settings.OLLAMA_MODEL)
        self._openai = OpenAIEngine(settings.LLM_API_KEY, settings.LLM_BASE_URL, settings.LLM_MODEL)

    @property
    def enabled(self) -> bool:
        if settings.USE_OLLAMA_FIRST:
            return self._ollama.is_running() or self._openai.available
        return self._openai.available or self._ollama.is_running()

    def chat(self, messages: list[dict[str, str]], **kwargs: Any) -> Optional[str]:
        if settings.USE_OLLAMA_FIRST or not self._openai.available:
            if self._ollama.is_running():
                return self._ollama.chat(messages, **kwargs)
        if self._openai.available:
            return self._openai.chat(messages, **kwargs)
        return None


ai_engine = AIEngine()
