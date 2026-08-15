# OmniCore-AI API

Base URL: `http://localhost:8000` · Interactive docs: `http://localhost:8000/docs`

All market data is cached in Redis for 24 hours by default
(`MARKET_CACHE_TTL_SECONDS`). Every request is logged with a request id.

---

## Module 1 — Market analysis

### `GET /api/market/analysis`
Analyze a district: median/avg/min/max price, deal count, next-month forecast
and chart payloads.

Query params: `area` (required, e.g. `Marina`, `JLT`, `Downtown`), `property_type` (`apartment` | `villa`).

```bash
curl "http://localhost:8000/api/market/analysis?area=Marina&property_type=apartment"
```

Response (truncated):
```json
{
  "area": "Dubai Marina",
  "property_type": "apartment",
  "found": true,
  "deal_count": 117,
  "median_price": 11155.0,
  "avg_price": 11268.42,
  "min_price": 8240,
  "max_price": 14890,
  "forecast": {
    "next_month_price": 14591.48,
    "change_percent": 30.8,
    "direction": "up",
    "note": "Forecast is a linear extrapolation of the last 12 monthly medians."
  },
  "chart": { "labels": [...], "datasets": [...] },
  "forecast_chart": { ... },
  "deals": [ { "id": "DLD-00001", "date": "2026-08-15", "bedrooms": 2, ... } ]
}
```

Errors: `404` unknown area · `400` invalid property type.

### `GET /api/property/comps`
Comparable transactions (comps) for a given bedroom count and area.

Query params: `bedrooms` (1–6), `area`, `limit` (1–25, default 8).

```bash
curl "http://localhost:8000/api/property/comps?bedrooms=2&area=JLT&limit=5"
```

### `GET /api/trends`
Monthly median/avg price series with per-month transaction counts.

Query params: `area`, `months` (1–24, default 6).

```bash
curl "http://localhost:8000/api/trends?area=Downtown&months=6"
```

### `GET /api/market/areas`
List of supported districts.

### `GET /api/market/heatmap`
Median 2BR apartment rent per district with a 5-level color code
(`affordable` → `luxury`) used for the price map.

### `GET /api/market/latest`
Most recent transactions (`area` optional, `limit` default 10).

---

## Module 2 — Inbound leads

### `POST /api/whatsapp/webhook`
Twilio WhatsApp webhook. Twilio sends `x-www-form-urlencoded` with `From` and
`Body`; the bot answers with TwiML.

```bash
curl -X POST "http://localhost:8000/api/whatsapp/webhook" \
  -d "From=whatsapp%3A%2B971500000001&Body=Hello%2C%20I%20need%20a%202BR%20in%20Marina"
```

### `POST /api/telegram/webhook`
Telegram webhook. POST the Telegram `Update` JSON; the bot replies to the chat.

### `POST /api/chat/test`
Bot simulator used by the agent dashboard and demo scripts.

```bash
curl -X POST "http://localhost:8000/api/chat/test" \
  -H "Content-Type: application/json" \
  -d '{"session_id":"demo","channel":"web","text":"8000"}'
```

### `GET /api/chat/start`
Start a fresh dialog (greeting message) for a given `session_id`.

### `GET /api/leads`
All captured leads (channel, budget, bedrooms, area, move-in, temperature,
score, status).

### `GET /api/notifications`
Agent notifications. `?unread_only=true` filters to unread. Hot leads
automatically create a notification and (optionally) notify agents.

### `GET /api/static/listings/{id}.svg`
Generated SVG card image for a listing (used in the chat dashboard).

### `GET /health`
Service health + capability flags (LLM, Twilio, Telegram, Redis enabled?).

---

## Conversation flow (bot)

```
greeting ─▶ budget ─▶ bedrooms ─▶ area ─▶ move-in ─▶ done
             │           │          │         │
             └── invalid input re-asks the same question ──┘
```

On completion the bot:
1. qualifies the lead (hot / warm / cold, score 0–100),
2. saves the lead + full dialog to the database,
3. returns 3–5 rental listings within budget,
4. hands off to Calendly for an agent call,
5. notifies agents for **hot** leads.

Languages: English, Russian, Arabic (auto-detected per message).
