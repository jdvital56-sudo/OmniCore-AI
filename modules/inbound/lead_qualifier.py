"""
Lead qualification: converts collected dialog data into a hot/warm/cold
score and triggers agent notifications for hot leads.

Scoring is transparent and rule-based (works without any LLM):
    budget      +20    answered budget
    bedrooms    +15    answered bedrooms
    area        +15    provided a concrete area
    move_in     +15    provided a move-in date
    affordable  +15    budget >= median rent for the area/type
    completed   +15    reached the end of the dialog
    lang        +5     language detected

    >= 75  -> hot    (agent must call within 15 minutes)
    >= 45  -> warm   (agent calls same day)
    else   -> cold   (nurture sequence / newsletter)
"""
from __future__ import annotations

import logging
from typing import Any, Optional

from modules.inbound import storage
from modules.market_analysis.dld_client import dld_client, list_areas, normalize_area

logger = logging.getLogger("omnicore.qualifier")

HOT = "hot"
WARM = "warm"
COLD = "cold"


class LeadQualifier:
    def qualify(
        self,
        budget: Optional[float] = None,
        bedrooms: Optional[int] = None,
        area: Optional[str] = None,
        move_in_date: Optional[str] = None,
        language: str = "en",
        messages_in_dialog: int = 0,
        source_text: str = "",
    ) -> dict[str, Any]:
        score = 0
        reasons: list[str] = []

        if budget is not None:
            score += 20
            reasons.append("budget provided")
        if bedrooms is not None:
            score += 15
            reasons.append("bedrooms provided")
        if area:
            score += 15
            reasons.append(f"area provided ({area})")
        if move_in_date:
            score += 15
            reasons.append("move-in date provided")
        if messages_in_dialog >= 4:
            score += 15
            reasons.append("completed dialog")
        if language:
            score += 5
            reasons.append(f"language: {language}")

        affordable = self._affordable(budget, area, bedrooms)
        if affordable:
            score += 15
            reasons.append("budget >= area median (affordable)")

        temperature = self._temperature(score)
        return {
            "score": score,
            "temperature": temperature,
            "affordable": bool(affordable),
            "reasons": reasons,
            "next_action": self._next_action(temperature),
            "budget": budget,
            "bedrooms": bedrooms,
            "area": area,
            "move_in_date": move_in_date,
            "language": language,
        }

    def attach_notifications(self, lead_info: dict[str, Any], area: Optional[str] = None,
                             budget: Optional[float] = None) -> None:
        if lead_info.get("temperature") != HOT:
            return
        message = (
            f"HOT LEAD - {lead_info['temperature'].upper()} (score {lead_info['score']}) | "
            f"area={area} budget={budget} bedrooms={lead_info.get('bedrooms')} "
            f"move_in={lead_info.get('move_in_date')} | action: {lead_info.get('next_action')}"
        )
        storage.notify_agents(message, kind="hot_lead")
        logger.info("Hot lead notification sent")

    # ------------------------------------------------------------------
    @staticmethod
    def _temperature(score: int) -> str:
        if score >= 75:
            return HOT
        if score >= 45:
            return WARM
        return COLD

    @staticmethod
    def _next_action(temperature: str) -> str:
        return {
            HOT: "Call within 15 minutes",
            WARM: "Call within the same day",
            COLD: "Add to nurture sequence",
        }[temperature]

    @staticmethod
    def _affordable(budget: Optional[float], area: Optional[str],
                    bedrooms: Optional[int]) -> bool:
        if not budget or not area:
            return False
        canonical = normalize_area(area)
        if canonical not in list_areas():
            return False
        rows = dld_client.transactions(area=canonical, property_type="apartment",
                                       bedrooms=bedrooms)
        if not rows:
            return False
        prices = [r["rent_monthly_aed"] for r in rows]
        import statistics
        median = statistics.median(prices)
        return budget >= median * 0.9
