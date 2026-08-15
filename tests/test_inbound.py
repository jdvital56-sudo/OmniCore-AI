"""
Tests for Module 2 — inbound leads (dialog, qualification, storage, channels).
"""
import pytest

from fastapi.testclient import TestClient

from main import app
from modules.inbound import storage
from modules.inbound.dialog_manager import (
    detect_language,
    dialog_manager,
    parse_bedrooms,
    parse_budget,
)
from modules.inbound.lead_qualifier import LeadQualifier
from modules.inbound.listings import find_listings, listing_by_id
from modules.inbound.whatsapp_handler import build_twiml_reply, handle_twilio_webhook

client = TestClient(app)


class TestParsing:
    def test_parse_budget(self):
        assert parse_budget("8000") == 8000
        assert parse_budget("8,500 AED") == 8500
        assert parse_budget("10 000") == 10000
        assert parse_budget("8") == 8000
        assert parse_budget("hello") is None
        assert parse_budget("Здравствуйте! Сдаётся ли 2-комнатная квартира до 8,000 AED?") == 8000

    def test_parse_bedrooms(self):
        assert parse_bedrooms("2") == 2
        assert parse_bedrooms("two") == 2
        assert parse_bedrooms("три") == 3
        assert parse_bedrooms("اثنان") == 2
        assert parse_bedrooms("9") is None

    def test_detect_language(self):
        assert detect_language("Hello, is this available?") == "en"
        assert detect_language("Здравствуйте, сдаётся квартира?") == "ru"
        assert detect_language("هل الشقة متاحة؟") == "ar"


class TestQualifier:
    def test_hot_lead(self):
        q = LeadQualifier()
        info = q.qualify(budget=12000, bedrooms=2, area="Dubai Marina",
                         move_in_date="2026-09-01", language="en", messages_in_dialog=4)
        assert info["temperature"] == "hot"
        assert info["score"] >= 75

    def test_cold_lead(self):
        q = LeadQualifier()
        info = q.qualify()
        assert info["temperature"] == "cold"

    def test_affordability(self):
        q = LeadQualifier()
        assert q._affordable(12000, "Marina", 2) is True
        assert q._affordable(1000, "Marina", 2) is False


class TestDialogManager:
    def test_full_dialog(self):
        sid = "test-full"
        dialog_manager.start(sid, "test", name="Alex", lang="en")
        for msg in ["8000", "2", "Marina", "ASAP"]:
            reply = dialog_manager.handle(sid, "test", msg)
        assert reply["done"] is True
        assert reply["temperature"] in ("hot", "warm", "cold")
        assert reply["listings"], "expected listing suggestions"
        assert "booking" in reply["text"].lower() or "calendly" in reply["text"].lower()

    def test_dialog_respects_bad_input(self):
        sid = "test-bad"
        dialog_manager.start(sid, "test", lang="en")
        reply = dialog_manager.handle(sid, "test", "not a number")
        assert "budget" in reply["text"].lower()

    def test_arabic_dialog(self):
        sid = "test-ar"
        dialog_manager.start(sid, "test", lang="ar")
        reply = dialog_manager.handle(sid, "test", "مرحبا")
        assert reply["text"]  # arabic reply returned

    def test_restarts_when_no_state(self):
        reply = dialog_manager.handle("never-started", "test", "hello")
        assert "budget" in reply["text"].lower()


class TestListings:
    def test_find_listings_within_budget(self):
        listings = find_listings(area="Dubai Marina", bedrooms=2, budget=8000, limit=5)
        assert 1 <= len(listings) <= 5
        for l in listings:
            assert l["image_url"].startswith("/api/static/listings/")
            assert l["rent_monthly_aed"] > 0

    def test_listing_by_id(self):
        rows = find_listings(area="JLT", bedrooms=2, budget=10000, limit=1)
        assert rows
        found = listing_by_id(rows[0]["id"])
        assert found and found["id"] == rows[0]["id"]

    def test_listing_svg(self):
        from modules.inbound.listings import listing_svg
        rows = find_listings(area="Marina", bedrooms=2, budget=8000, limit=1)
        svg = listing_svg(rows[0])
        assert svg.startswith(b"<svg")


class TestStorage:
    def test_save_and_list_lead(self):
        lead = storage.save_lead({
            "session_id": "test-lead-1", "channel": "test", "budget": 8000,
            "bedrooms": 2, "area": "Dubai Marina", "temperature": "hot",
            "score": 85, "language": "en", "status": "new",
        })
        assert lead is not None and lead.id > 0
        found = [l for l in storage.list_leads() if l["session_id"] == "test-lead-1"]
        assert found and found[0]["temperature"] == "hot"

    def test_notifications(self):
        storage.notify_agents("HOT LEAD test", kind="hot_lead")
        items = storage.list_notifications(unread_only=True)
        assert any("HOT LEAD test" in i["message"] for i in items)


class TestChannels:
    def test_whatsapp_flow(self):
        from modules.inbound.whatsapp_handler import process_whatsapp_message
        r = process_whatsapp_message("+971500000001", "Hello")
        assert r["text"]
        r2 = process_whatsapp_message("+971500000001", "8000")
        assert "bedroom" in r2["text"].lower() or "غرف" in r2["text"]

    def test_twiml_build(self):
        reply = {"text": "Hello <world> & friends", "listings": []}
        twiml = build_twiml_reply(reply)
        assert "<Response>" in twiml and "<Message>" in twiml

    def test_twilio_webhook(self):
        body = b"From=whatsapp%3A%2B971500000002&Body=8000"
        twiml = handle_twilio_webhook(body)
        assert "<Response>" in twiml

    def test_chat_test_endpoint(self):
        client.post("/api/chat/test", json={"session_id": "api-test", "channel": "web", "text": "hello"})
        r = client.post("/api/chat/test", json={"session_id": "api-test", "channel": "web", "text": "8000"})
        assert r.status_code == 200
        assert r.json()["text"]

    def test_leads_and_notifications_endpoints(self):
        assert client.get("/api/leads").status_code == 200
        assert client.get("/api/notifications").status_code == 200

    def test_listing_svg_endpoint(self):
        from modules.inbound.listings import find_listings
        l = find_listings(area="Marina", bedrooms=2, budget=8000, limit=1)[0]
        r = client.get(f"/api/static/listings/{l['id']}.svg")
        assert r.status_code == 200
        assert r.headers["content-type"].startswith("image/svg")
