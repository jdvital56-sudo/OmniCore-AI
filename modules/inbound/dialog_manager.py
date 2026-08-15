"""
Conversation manager: state machine that guides a prospect through
budget -> bedrooms -> area -> move-in date, qualifies the lead and hands
off to property listings + Calendly booking.

State is stored in Redis (24h-less TTL) with an in-memory fallback, so
the bot keeps working without Redis. All dialogs are persisted to the
database via `storage.save_message`.
"""
from __future__ import annotations

import logging
import re
import time
from typing import Any, Optional

from core.memory import cache
from core.security import sanitize_text
from modules.inbound import storage
from modules.inbound.lead_qualifier import LeadQualifier
from modules.inbound.listings import find_listings
from modules.market_analysis.dld_client import list_areas, normalize_area

logger = logging.getLogger("omnicore.dialog")

STATE_TTL = 1800  # 30 minutes of inactivity resets the dialog

NUM_WORDS = {"one": 1, "two": 2, "three": 3, "four": 4, "five": 5,
             "1": 1, "2": 2, "3": 3, "4": 4, "5": 5}
RU_NUM_WORDS = {"один": 1, "два": 2, "три": 3, "четыре": 4, "пять": 5}
AR_NUM_WORDS = {"واحد": 1, "اثنان": 2, "اثنين": 2, "ثلاثة": 3, "أربعة": 4, "خمسة": 5}

ARABIC_RE = re.compile(r"[\u0600-\u06FF]")
CYRILLIC_RE = re.compile(r"[\u0400-\u04FF]")

TRANSLATIONS: dict[str, dict[str, str]] = {
    "en": {
        "greeting": "Hello {name}! I'm OmniCore-AI, your Dubai rental assistant. "
                    "I'll help you find the perfect property in a couple of minutes.\n\n"
                    "First, what is your monthly budget in AED? (e.g. 8000)",
        "ask_budget": "Great. What monthly budget are you considering in AED?",
        "bad_budget": "Please enter a number, e.g. 8000 or 10000. What is your monthly budget in AED?",
        "ask_bedrooms": "How many bedrooms do you need? (1-5)",
        "bad_bedrooms": "Please choose a number of bedrooms between 1 and 5.",
        "ask_area": "Which area would you prefer? Popular: Marina, JLT, Downtown, "
                    "Business Bay, Palm Jumeirah, Dubai Hills, JVC.",
        "bad_area": "I don't know the area \"{area}\". Please pick one of: {areas}",
        "ask_move_in": "When are you planning to move in? (e.g. 2026-09-01 or ASAP)",
        "completing": "Thank you! I'm finding the best options for you now...",
        "done_header": "Here are the best matches for {area} with {bedrooms} BR up to AED {budget}:\n\n",
        "done_no_listings": "I couldn't find listings within that budget in {area}. "
                            "Here are the closest options:\n\n",
        "booking": "\n\nOur agent can show you these properties. Book a call here: {link}",
        "fallback": "Could you rephrase that? Just tell me your budget, bedrooms, area "
                    "or move-in date.",
    },
    "ru": {
        "greeting": "Здравствуйте, {name}! Я OmniCore-AI — ассистент по аренде в Дубае. "
                    "Помогу подобрать недвижимость за пару минут.\n\n"
                    "Сначала: какой у вас месячный бюджет в AED? (например, 8000)",
        "ask_budget": "Отлично. Какой месячный бюджет вы рассматриваете в AED?",
        "bad_budget": "Пожалуйста, введите число, например 8000 или 10000.",
        "ask_bedrooms": "Сколько комнат вам нужно? (1-5)",
        "bad_bedrooms": "Пожалуйста, выберите количество комнат от 1 до 5.",
        "ask_area": "Какой район предпочитаете? Популярные: Marina, JLT, Downtown, "
                    "Business Bay, Palm Jumeirah, Dubai Hills, JVC.",
        "bad_area": "Я не знаю район \"{area}\". Выберите один из: {areas}",
        "ask_move_in": "Когда планируете заезд? (например, 2026-09-01 или ASAP)",
        "completing": "Спасибо! Подбираю лучшие варианты для вас...",
        "done_header": "Лучшие варианты в {area}, {bedrooms} кв., до AED {budget}:\n\n",
        "done_no_listings": "Не нашёл варианты в этом бюджете в районе {area}. "
                            "Вот самые близкие:\n\n",
        "booking": "\n\nНаш агент может показать эти объекты. Запишитесь на звонок: {link}",
        "fallback": "Переформулируйте, пожалуйста. Просто укажите бюджет, комнаты, район "
                    "или дату заезда.",
    },
    "ar": {
        "greeting": "مرحباً {name}! أنا OmniCore-AI مساعدكم في إيجار العقارات بدبي. "
                    "سأساعدك في العثور على العقار المناسب خلال دقائق.\n\n"
                    "أولاً: ما هي ميزانيتكم الشهرية بالدرهم؟ (مثال 8000)",
        "ask_budget": "ممتاز. ما هي الميزانية الشهرية التي تفكر فيها بالدرهم؟",
        "bad_budget": "الرجاء إدخال رقم، مثل 8000 أو 10000.",
        "ask_bedrooms": "كم عدد الغرف التي تحتاجها؟ (1-5)",
        "bad_bedrooms": "الرجاء اختيار عدد غرف بين 1 و 5.",
        "ask_area": "ما المنطقة المفضلة؟ الشائعة: مارينا، جي إل تي، داون تاون، "
                    "بزنس باي، بالم جميرا، دبي هيلز، جي في سي.",
        "bad_area": "لا أعرف منطقة \"{area}\". اختر واحدة من: {areas}",
        "ask_move_in": "متى تخطط للانتقال؟ (مثال 2026-09-01 أو في أقرب وقت)",
        "completing": "شكراً! أبحث الآن عن أفضل الخيارات...",
        "done_header": "أفضل الخيارات في {area}، {bedrooms} غرف، حتى AED {budget}:\n\n",
        "done_no_listings": "لم أجد خيارات ضمن الميزانية في {area}. إليك أقرب الخيارات:\n\n",
        "booking": "\n\nيمكن لوكيلنا أن يريك هذه العقارات. احجز مكالمة: {link}",
        "fallback": "هل يمكنك إعادة الصياغة؟ أخبرني بالميزانية أو الغرف أو المنطقة "
                    "أو تاريخ الانتقال.",
    },
}

DEFAULT_LANG = "en"


def detect_language(text: str) -> str:
    if ARABIC_RE.search(text):
        return "ar"
    if CYRILLIC_RE.search(text):
        return "ru"
    return DEFAULT_LANG


def _t(lang: str, key: str) -> str:
    return TRANSLATIONS.get(lang, TRANSLATIONS[DEFAULT_LANG]).get(
        key, TRANSLATIONS[DEFAULT_LANG][key])


def parse_budget(text: str) -> Optional[float]:
    cleaned = text.replace(",", "").replace(" ", "")
    nums = [float(n) for n in re.findall(r"\d+(?:\.\d+)?", cleaned)]
    if not nums:
        return None
    # a realistic monthly rent in AED is >= 500; prefer the largest such value
    real = [n for n in nums if n >= 500]
    if real:
        return max(real)
    # single small value: user probably meant thousands, e.g. "8" -> 8000
    if len(nums) == 1:
        return nums[0] * 1000
    return None


def parse_bedrooms(text: str) -> Optional[int]:
    raw = text.strip().lower()
    mapping = {**NUM_WORDS, **RU_NUM_WORDS, **AR_NUM_WORDS}
    if raw in mapping:
        return mapping[raw]
    m = re.search(r"\d+", raw)
    if m:
        val = int(m.group())
        if 1 <= val <= 6:
            return val
    return None


class DialogManager:
    def __init__(self, qualifier: Optional[LeadQualifier] = None):
        self.qualifier = qualifier or LeadQualifier()
        self._mem: dict[str, dict[str, Any]] = {}

    # ------------------------------------------------------------------
    # state
    # ------------------------------------------------------------------
    def _key(self, session_id: str) -> str:
        return f"dialog:{session_id}"

    def _get_state(self, session_id: str) -> Optional[dict[str, Any]]:
        cached = cache.get(self._key(session_id))
        if cached is not None:
            return cached
        return self._mem.get(session_id)

    def _set_state(self, session_id: str, state: dict[str, Any]) -> None:
        cache.set(self._key(session_id), state, ttl=STATE_TTL)
        self._mem[session_id] = state

    def _clear(self, session_id: str) -> None:
        cache.delete(self._key(session_id))
        self._mem.pop(session_id, None)

    # ------------------------------------------------------------------
    # public API
    # ------------------------------------------------------------------
    def start(self, session_id: str, channel: str, name: str = "", lang: str = "") -> dict[str, Any]:
        state = {"step": "budget", "data": {}, "lang": lang or DEFAULT_LANG,
                 "started_at": time.time()}
        self._set_state(session_id, state)
        storage.save_message(session_id, channel, "bot", _t(state["lang"], "greeting").format(name=name or ""))
        return {"text": _t(state["lang"], "greeting").format(name=name or ""), "state": "budget"}

    def handle(self, session_id: str, channel: str, text: str) -> dict[str, Any]:
        text = sanitize_text(text, max_len=300)
        state = self._get_state(session_id)
        if state is None:
            return self.start(session_id, channel, lang=detect_language(text))

        # update language mid-conversation if it clearly changed
        lang = detect_language(text)
        if lang != state["lang"]:
            state["lang"] = lang

        storage.save_message(session_id, channel, "user", text)

        step = state["step"]
        data = state["data"]
        reply: dict[str, Any]

        if step == "budget":
            budget = parse_budget(text)
            if budget is None:
                reply = {"text": _t(lang, "bad_budget")}
            else:
                data["budget"] = budget
                state["step"] = "bedrooms"
                reply = {"text": _t(lang, "ask_bedrooms")}
        elif step == "bedrooms":
            beds = parse_bedrooms(text)
            if beds is None:
                reply = {"text": _t(lang, "bad_bedrooms")}
            else:
                data["bedrooms"] = beds
                state["step"] = "area"
                reply = {"text": _t(lang, "ask_area")}
        elif step == "area":
            area = normalize_area(text)
            if area not in list_areas():
                reply = {"text": _t(lang, "bad_area").format(area=text[:40], areas=", ".join(list_areas()))}
            else:
                data["area"] = area
                state["step"] = "move_in"
                reply = {"text": _t(lang, "ask_move_in")}
        elif step == "move_in":
            data["move_in_date"] = text[:20] or "ASAP"
            state["step"] = "done"
            storage.save_message(session_id, channel, "bot", _t(lang, "completing"))
            reply = self._finish(session_id, channel, state)
        else:
            reply = {"text": _t(lang, "fallback")}

        self._set_state(session_id, state)
        storage.save_message(session_id, channel, "bot", reply["text"])
        return reply

    def _finish(self, session_id: str, channel: str, state: dict[str, Any]) -> dict[str, Any]:
        data = state["data"]
        lang = state["lang"]
        budget = data.get("budget")
        bedrooms = data.get("bedrooms")
        area = data.get("area")
        move_in = data.get("move_in_date", "ASAP")

        listings = find_listings(area=area, bedrooms=bedrooms, budget=budget, limit=5)

        # qualify the lead
        lead_info = self.qualifier.qualify(
            budget=budget, bedrooms=bedrooms, area=area,
            move_in_date=move_in, language=lang,
            messages_in_dialog=4, source_text=state.get("data", {}).get("source_text", ""),
        )
        self.qualifier.attach_notifications(lead_info, area=area, budget=budget)

        # persist lead
        storage.save_lead({
            "session_id": session_id,
            "channel": channel,
            "budget": budget,
            "bedrooms": bedrooms,
            "area": area or "",
            "move_in_date": move_in,
            "temperature": lead_info["temperature"],
            "score": lead_info["score"],
            "language": lang,
            "status": "new",
            "source_text": f"move_in={move_in}",
        })

        from modules.inbound.calendar_integration import booking_link
        link = booking_link(lead=lead_info, area=area, budget=budget)

        if listings:
            header = _t(lang, "done_header").format(area=area, bedrooms=bedrooms,
                                                    budget=int(budget) if budget else "?")
            body = "\n".join(l["summary"] for l in listings)
        else:
            header = _t(lang, "done_no_listings").format(area=area)
            body = ""

        text = header + body + _t(lang, "booking").format(link=link)
        return {
            "text": text,
            "state": "done",
            "temperature": lead_info["temperature"],
            "score": lead_info["score"],
            "listings": listings,
            "booking_link": link,
            "done": True,
        }


dialog_manager = DialogManager()
