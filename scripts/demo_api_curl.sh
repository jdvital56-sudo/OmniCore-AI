#!/bin/bash
# OmniCore-AI API examples (run against a started backend on :8000)
set -e
API="${API:-http://localhost:8000}"

echo "== 1. Market analysis: Dubai Marina apartments =="
curl -s "$API/api/market/analysis?area=Marina&property_type=apartment" | python3 -m json.tool

echo "== 2. Property comps: 2BR in JLT =="
curl -s "$API/api/property/comps?bedrooms=2&area=JLT&limit=5" | python3 -m json.tool

echo "== 3. Price trends: Downtown, 6 months =="
curl -s "$API/api/trends?area=Downtown&months=6" | python3 -m json.tool

echo "== 4. Available areas =="
curl -s "$API/api/market/areas"

echo "== 5. Price map (heatmap) =="
curl -s "$API/api/market/heatmap" | python3 -m json.tool

echo "== 6. WhatsApp webhook (simulated Twilio POST) =="
curl -s -X POST "$API/api/whatsapp/webhook" \
  -d "From=whatsapp%3A%2B971500000001&Body=Hello%2C%20I%20need%20a%202BR%20in%20Marina"

echo "== 7. Chat bot simulator: budget -> bedrooms -> area -> move-in =="
for m in 8000 2 Marina ASAP; do
  curl -s -X POST "$API/api/chat/test" \
    -H "Content-Type: application/json" \
    -d "{\"session_id\":\"curl-demo\",\"channel\":\"web\",\"text\":\"$m\"}" | python3 -c "import json,sys; print(json.load(sys.stdin)['text'][:140])"
done

echo "== 8. Leads + agent notifications =="
curl -s "$API/api/leads" | python3 -c "import json,sys; d=json.load(sys.stdin); print('leads:', len(d['leads']))"
curl -s "$API/api/notifications" | python3 -c "import json,sys; d=json.load(sys.stdin); [print('NOTIF:', n['message']) for n in d['notifications']]"

echo "== 9. Health check =="
curl -s "$API/health"
