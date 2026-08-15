"""
OmniCore-AI central configuration.

Loads values from environment variables (and .env file). Every setting
has a safe default so the MVP runs out-of-the-box without any external
services configured.
"""
from __future__ import annotations

import os
from functools import lru_cache
from pathlib import Path

from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent.parent
load_dotenv(BASE_DIR / ".env")


def _get_bool(name: str, default: bool = False) -> bool:
    return os.getenv(name, str(default)).lower() in {"1", "true", "yes", "on"}


class Settings:
    """Application settings."""

    APP_NAME: str = "OmniCore-AI"
    ENVIRONMENT: str = os.getenv("ENVIRONMENT", "development")
    LOG_LEVEL: str = os.getenv("LOG_LEVEL", "INFO")
    SECRET_KEY: str = os.getenv("SECRET_KEY", "change-me-in-production")

    # --- Storage -----------------------------------------------------
    DATABASE_URL: str = os.getenv(
        "DATABASE_URL", "sqlite:///./omnicore.db"
    )
    REDIS_URL: str = os.getenv("REDIS_URL", "")
    CHROMADB_PATH: str = os.getenv("CHROMADB_PATH", "./data/chroma")

    # --- LLM (optional; project-scoped user vars only) ---------------
    LLM_API_KEY: str = os.getenv("USER_LLM_API_KEY", "")
    LLM_BASE_URL: str = os.getenv("USER_LLM_BASE_URL", "https://api.openai.com/v1")
    LLM_MODEL: str = os.getenv("USER_LLM_MODEL", "gpt-4o-mini")
    OLLAMA_URL: str = os.getenv("OLLAMA_URL", "http://localhost:11434")
    OLLAMA_MODEL: str = os.getenv("OLLAMA_MODEL", "llama3.2")
    USE_OLLAMA_FIRST: bool = _get_bool("USE_OLLAMA_FIRST", False)

    # --- WhatsApp / Twilio ------------------------------------------
    TWILIO_ACCOUNT_SID: str = os.getenv("TWILIO_ACCOUNT_SID", "")
    TWILIO_AUTH_TOKEN: str = os.getenv("TWILIO_AUTH_TOKEN", "")
    TWILIO_WHATSAPP_NUMBER: str = os.getenv("TWILIO_WHATSAPP_NUMBER", "")

    # --- Telegram ----------------------------------------------------
    TELEGRAM_BOT_TOKEN: str = os.getenv("TELEGRAM_BOT_TOKEN", "")

    # --- Calendly ----------------------------------------------------
    CALENDLY_API_KEY: str = os.getenv("CALENDLY_API_KEY", "")
    CALENDLY_EVENT_URL: str = os.getenv(
        "CALENDLY_EVENT_URL", "https://calendly.com/your-agency/discovery-call"
    )

    GOOGLE_CALENDAR_ID: str = os.getenv("GOOGLE_CALENDAR_ID", "")

    # --- Market analysis ---------------------------------------------
    MARKET_CACHE_TTL_SECONDS: int = int(os.getenv("MARKET_CACHE_TTL_SECONDS", "86400"))
    DLD_DEMO_FALLBACK: bool = _get_bool("DLD_DEMO_FALLBACK", True)

    @property
    def redis_enabled(self) -> bool:
        return bool(self.REDIS_URL)

    @property
    def llm_enabled(self) -> bool:
        return bool(self.LLM_API_KEY)

    @property
    def twilio_enabled(self) -> bool:
        return all([self.TWILIO_ACCOUNT_SID, self.TWILIO_AUTH_TOKEN])

    @property
    def telegram_enabled(self) -> bool:
        return bool(self.TELEGRAM_BOT_TOKEN)

    @property
    def calendly_enabled(self) -> bool:
        return bool(self.CALENDLY_API_KEY)


@lru_cache
def get_settings() -> Settings:
    return Settings()


settings = get_settings()
