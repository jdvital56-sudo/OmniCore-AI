# OmniCore-AI

**AI-операционная система для агентств недвижимости в Дубае / AI operating system for Dubai real-estate agencies**

MVP из двух модулей (two MVP modules):

1. **Анализ рынка (Market Analysis)** — статистика и прогнозы по данным Dubai Land Department (DLD): медианные цены, диапазоны, количество сделок, динамика за 6–12 месяцев, прогноз на следующий месяц, карта цен по районам.
2. **Чат-бот для лидов (Inbound Lead Bot)** — автоматическая обработка запросов арендаторов в **WhatsApp** (Twilio) и **Telegram**: сбор параметров (бюджет, комнаты, район, дата заезда), квалификация лида (горячий/тёплый/холодный), 3–5 вариантов объектов, запись на встречу через Calendly. Поддержка EN / RU / AR.

## Стек / Stack
Python 3.10+, FastAPI, SQLAlchemy, React + Chart.js (Vite), PostgreSQL, Redis, ChromaDB (опционально), Ollama + OpenAI (опционально), Docker.

## Быстрый запуск / Quick start

```bash
# Вариант 1 — Docker (PostgreSQL + Redis + backend + frontend)
docker-compose up --build
# UI: http://localhost:3000 · API docs: http://localhost:8000/docs

# Вариант 2 — без Docker (демо, всё работает офлайн)
pip install -r requirements.txt
python -m uvicorn main:app --port 8000 &
cd web_ui && npm install && npm run dev
# UI: http://localhost:5173

# Вариант 3 — скрипт запуска обоих сервисов
./start.sh
```

## Структура / Structure

```
core/                     # config, memory (Redis+ChromaDB), ai_engine (Ollama+OpenAI), security, orchestrator
modules/market_analysis/  # Модуль 1: api, analyzer, visualizer, dld_client
modules/inbound/          # Модуль 2: whatsapp_handler, telegram_handler, dialog_manager, lead_qualifier, calendar_integration, storage, listings
web_ui/                   # React + Chart.js (Vite) — pages/market_analysis.js, pages/chat_dashboard.js
docs/                     # API.md, USER_GUIDE.md (RU/EN)
tests/                    # pytest: test_market_analysis.py, test_inbound.py
scripts/                  # demo_market_analysis.py, demo_inbound.py, demo_api_curl.sh
```

## Демо / Demo

```bash
python scripts/demo_market_analysis.py "Dubai Marina" apartment   # отчёт по рынку
python scripts/demo_inbound.py                                    # диалог бота с лидом
bash scripts/demo_api_curl.sh                                     # примеры curl
```

## API (основные эндпоинты)

| Метод | Путь | Описание |
|---|---|---|
| GET | `/api/market/analysis?area=Marina&property_type=apartment` | анализ района |
| GET | `/api/property/comps?bedrooms=2&area=JLT` | сопоставимые сделки |
| GET | `/api/trends?area=Downtown&months=6` | динамика цен |
| GET | `/api/market/heatmap` | карта цен |
| POST | `/api/whatsapp/webhook` | Twilio webhook |
| POST | `/api/telegram/webhook` | Telegram webhook |
| POST | `/api/chat/test` | симулятор чат-бота |
| GET | `/api/leads`, `/api/notifications` | лиды и уведомления |
| GET | `/health` | статус |

Полная документация: `docs/API.md`. Интерактивная: `http://localhost:8000/docs`.

## Конфигурация / Configuration
Скопируйте `.env.example` → `.env`. Все сервисы опциональны: без Redis — встроенный кэш, без PostgreSQL — SQLite, без ключей LLM/Twilio/Telegram — MVP продолжает работать (демо-режим). Подробности: `docs/USER_GUIDE.md`.

## Тесты / Tests

```bash
pytest tests/ -q   # 38 тестов: анализ рынка, диалоги, квалификация, каналы
```

## Внешние интеграции / External integrations

| Инструмент | Статус | Как используется |
|---|---|---|
| `vendor/property-comps-mcp-server` | клонирован | MCP-сервер с реальными данными DLD (1M+ сделок, API nwc-advisory.com). Подключён как live-источник в `dld_client._fetch_live()` (`DLD_DEMO_FALLBACK=False`). Из песочницы API отдаёт 403 → автоматический фолбэк на демо-данные. |
| `vendor/una-by-polydom` | клонирован | Референс AI-хоста для Airbnb. |
| `aibnbclean` (pip 2.9.0.0) | установлен | Уборка/уведомления Airbnb. CLI: `aibnbclean_login`, `aibnbclean_process`. |
| `Whatsapp-Chatbot` (BaraaZ95) | недоступен | GitHub возвращает 404 (репозиторий удалён/переименован). Наш собственный бот в `modules/inbound/` реализует ту же задачу. |

Интеграция live-источника DLD:

```bash
# включить реальные данные Property Comps (когда доступ к API открыт)
DLD_DEMO_FALLBACK=False python -m uvicorn main:app --port 8000
```

## Лицензия / License
MIT (в разработке) — прототип для демонстрации агентству.
