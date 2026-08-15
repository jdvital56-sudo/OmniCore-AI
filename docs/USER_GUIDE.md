# OmniCore-AI — Руководство для агентства недвижимости (Дубай)

OmniCore-AI — это AI-платформа для агентств недвижимости в Дубае. MVP состоит из двух модулей:

- **Анализ рынка** — статистика по районам, динамика цен, прогноз и карта цен.
- **Чат-бот для лидов** — автоматическая обработка входящих запросов в WhatsApp / Telegram с квалификацией лидов.

---

## Быстрый старт

```bash
# 1) Клонируйте репозиторий
git clone <repository-url> && cd OmniCore-AI

# 2) Без Docker — просто для демонстрации
pip install -r requirements.txt          # или: pip install fastapi uvicorn sqlalchemy redis httpx python-dotenv twilio python-telegram-bot
python -m uvicorn main:app --port 8000   # бэкенд
cd web_ui && npm install && npm run dev  # фронтенд на http://localhost:5173

# ИЛИ через Docker (PostgreSQL + Redis + backend + frontend)
docker-compose up --build
```

После запуска:
- Веб-интерфейс: `http://localhost:5173` (переключатель между "Market Analysis" и "Leads & Chat")
- API-документация: `http://localhost:8000/docs`
- Демо анализа рынка: `python scripts/demo_market_analysis.py "Dubai Marina" apartment`
- Демо чат-бота: `python scripts/demo_inbound.py`
- Примеры curl: `bash scripts/demo_api_curl.sh`

> **Важно:** MVP работает полностью без внешних сервисов — используется
> детерминированный демо-набор данных DLD и встроенное хранилище (SQLite + память).
> Подключение реальных источников описано ниже.

---

## Модуль 1. Анализ рынка

### Что показывает
- Медианная цена аренды в районе (AED/мес)
- Диапазон цен (мин/макс), средняя цена
- Количество сделок за 12 месяцев
- Прогноз цены на следующий месяц (линейная экстраполяция медиан)
- График динамики цен (12 мес), сравнительный график «сейчас / прогноз»
- Таблица последних сделок
- Карта цен по районам с цветовой индикацией (affordable → luxury)

### Как пользоваться
1. Откройте веб-интерфейс → вкладка **Market Analysis**.
2. Выберите район (например, Marina) и тип недвижимости.
3. Нажмите **Analyze market** — данные обновятся мгновенно (кэш 24 часа в Redis).

### API
См. `docs/API.md` — эндпоинты `/api/market/analysis`, `/api/property/comps`, `/api/trends`, `/api/market/heatmap`.

---

## Модуль 2. Чат-бот для лидов

### Сценарий диалога
1. **Приветствие** — бот представляется и спрашивает бюджет.
2. **Бюджет** (AED/мес).
3. **Количество комнат** (1–5).
4. **Район** — подсказки популярных районов.
5. **Дата заезда**.
6. **Результат** — квалификация лида, 3–5 вариантов недвижимости с учётом бюджета и ссылка на Calendly.

### Квалификация лидов
| Уровень | Баллы   | Действие агента             |
|---------|---------|-----------------------------|
| Горячий | ≥ 75    | Позвонить в течение 15 минут |
| Тёплый  | ≥ 45    | Позвонить в тот же день      |
| Холодный| < 45    | Nurture-последовательность  |

Горячие лиды автоматически создают **уведомление агенту** (панель «Leads & Chat» + лог).

### Поддержка языков
Русский, английский и арабский — язык определяется автоматически по сообщению.

### Каналы
- **WhatsApp** — Twilio webhook: `POST /api/whatsapp/webhook`
- **Telegram** — webhook: `POST /api/telegram/webhook` (или long-polling: `python -m modules.inbound.telegram_handler`)

---

## Подключение реальных сервисов (опционально)

Скопируйте `.env.example` в `.env` и заполните значения:

| Переменная | Назначение |
|---|---|
| `DATABASE_URL` | PostgreSQL (без неё — SQLite) |
| `REDIS_URL` | Redis для кэша/состояния диалогов (без неё — память) |
| `TWILIO_ACCOUNT_SID` / `TWILIO_AUTH_TOKEN` / `TWILIO_WHATSAPP_NUMBER` | WhatsApp |
| `TELEGRAM_BOT_TOKEN` | Telegram |
| `CALENDLY_EVENT_URL` / `CALENDLY_API_KEY` | Запись на встречу |
| `USER_LLM_API_KEY` / `USER_LLM_BASE_URL` / `USER_LLM_MODEL` | LLM-ответы (опционально) |
| `OLLAMA_URL` / `OLLAMA_MODEL` | Локальная LLM (Ollama) |

---

# OmniCore-AI — Agency User Guide (English)

OmniCore-AI is an AI platform for Dubai real-estate agencies. The MVP ships two modules:

- **Market Analysis** — district statistics, price dynamics, forecast and a price map.
- **Lead Bot** — automated WhatsApp/Telegram handling of inbound enquiries with lead qualification.

## Quick start

```bash
git clone <repository-url> && cd OmniCore-AI

# Without Docker (demo):
pip install -r requirements.txt
python -m uvicorn main:app --port 8000                 # backend
cd web_ui && npm install && npm run dev                # frontend at http://localhost:5173

# Or with Docker (PostgreSQL + Redis + backend + frontend):
docker-compose up --build
```

- Web UI: `http://localhost:5173` (toggle between "Market Analysis" and "Leads & Chat")
- API docs: `http://localhost:8000/docs`
- Market demo: `python scripts/demo_market_analysis.py "Dubai Marina" apartment`
- Lead bot demo: `python scripts/demo_inbound.py`
- curl examples: `bash scripts/demo_api_curl.sh`

> The MVP runs fully offline using a deterministic DLD demo dataset and built-in
> storage (SQLite + in-memory). See "Connecting real services" below.

## Module 1 — Market analysis
Median rent, min/max range, deal count, next-month forecast, 12-month price
chart, forecast comparison chart, recent-deals table and a color-coded price
map across districts.

## Module 2 — Lead bot
Greeting → budget → bedrooms → area → move-in date → qualification + 3–5
listings within budget + Calendly booking link. Hot leads (score ≥ 75) trigger
an agent notification. Supports English, Russian and Arabic (auto-detected).

## Connecting real services (optional)
Copy `.env.example` to `.env` and fill in `DATABASE_URL`, `REDIS_URL`,
`TWILIO_*`, `TELEGRAM_BOT_TOKEN`, `CALENDLY_*`, and optionally
`USER_LLM_*` / `OLLAMA_*` for AI-powered replies.
