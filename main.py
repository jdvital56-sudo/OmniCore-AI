"""
OmniCore-AI — entry point.

FastAPI application that wires together both MVP modules:
  * Module 1: market analysis (/api/market/*, /api/property/comps, /api/trends)
  * Module 2: inbound leads (WhatsApp/Telegram webhooks, leads dashboard)

Run:
    uvicorn main:app --host 0.0.0.0 --port 8000
"""
from __future__ import annotations

import logging

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse

from core.config import settings
from core.security import APIError, RequestLogger, setup_logging
from modules.inbound.api import router as inbound_router
from modules.market_analysis.api import router as market_router

setup_logging()
logger = logging.getLogger("omnicore.main")

app = FastAPI(
    title="OmniCore-AI",
    version="0.1.0",
    description="AI operating system for Dubai real-estate agencies. "
                "Market analysis + inbound lead bot.",
    docs_url="/docs",
    redoc_url="/redoc",
)
app.add_middleware(RequestLogger)


@app.exception_handler(APIError)
async def api_error_handler(request: Request, exc: APIError):
    return JSONResponse(status_code=exc.status_code,
                        content={"error": exc.message, "details": exc.details})


@app.get("/health")
def health():
    return {
        "status": "ok",
        "app": settings.APP_NAME,
        "environment": settings.ENVIRONMENT,
        "llm_enabled": settings.llm_enabled,
        "twilio_enabled": settings.twilio_enabled,
        "telegram_enabled": settings.telegram_enabled,
        "redis_enabled": settings.redis_enabled,
    }


@app.get("/")
def root():
    return {
        "app": settings.APP_NAME,
        "message": "OmniCore-AI is running. See /docs for the API.",
        "modules": ["market_analysis", "inbound"],
        "docs": "/docs",
    }


app.include_router(market_router)
app.include_router(inbound_router)

logger.info("OmniCore-AI started (environment=%s)", settings.ENVIRONMENT)
