"""
Tests for Module 1 — market analysis.
"""
import pytest

from fastapi.testclient import TestClient

from main import app
from modules.market_analysis.analyzer import analyzer
from modules.market_analysis.dld_client import dld_client, generate_demo_data, normalize_area
from modules.market_analysis.visualizer import deals_table, market_heatmap, price_trend_chart

client = TestClient(app)


class TestDLDClient:
    def test_demo_data_deterministic(self):
        a = generate_demo_data(seed=42)
        b = generate_demo_data(seed=42)
        assert len(a) == len(b) > 0
        assert [r["id"] for r in a] == [r["id"] for r in b]

    def test_normalize_area(self):
        assert normalize_area("JLT") == "Jumeirah Lake Towers"
        assert normalize_area("dubai marina") == "Dubai Marina"

    def test_filter_by_area(self):
        rows = dld_client.transactions(area="Dubai Marina", property_type="apartment")
        assert rows and all(r["area"] == "Dubai Marina" for r in rows)


class TestAnalyzer:
    def test_analyze_area(self):
        res = analyzer.analyze_area("Dubai Marina", "apartment")
        assert res["found"] is True
        assert res["median_price"] > 0
        assert res["min_price"] <= res["median_price"] <= res["max_price"]
        assert res["deal_count"] > 0
        assert res["forecast"]["next_month_price"] > 0
        assert res["forecast"]["direction"] in ("up", "down")

    def test_analyze_unknown_area(self):
        res = analyzer.analyze_area("Atlantis", "apartment")
        assert res["found"] is False

    def test_comps(self):
        res = analyzer.comps(bedrooms=2, area="JLT")
        assert res["found"] is True
        assert len(res["comparables"]) > 0
        for c in res["comparables"]:
            assert c["bedrooms"] == 2

    def test_trends(self):
        res = analyzer.trends("Downtown", months=6)
        assert res["found"] is True
        assert 1 <= len(res["series"]) <= 6


class TestVisualizer:
    def test_price_trend_chart(self):
        series = analyzer.trends("Marina", 6)["series"]
        chart = price_trend_chart(series)
        assert chart["labels"]
        assert chart["datasets"][0]["data"]

    def test_heatmap(self):
        hm = market_heatmap()
        assert hm["areas"]
        assert all(a["color"] for a in hm["areas"])

    def test_deals_table(self):
        deals = dld_client.latest_deals(area="Marina", limit=5)
        table = deals_table(deals)
        assert len(table) == 5
        assert table[0]["price"] > 0


class TestMarketAPI:
    def test_analysis_endpoint(self):
        r = client.get("/api/market/analysis", params={"area": "Marina", "property_type": "apartment"})
        assert r.status_code == 200
        body = r.json()
        assert body["median_price"] > 0
        assert "chart" in body and "forecast_chart" in body

    def test_analysis_unknown_area_404(self):
        r = client.get("/api/market/analysis", params={"area": "Nope"})
        assert r.status_code == 404

    def test_analysis_bad_type_400(self):
        r = client.get("/api/market/analysis", params={"area": "Marina", "property_type": "castle"})
        assert r.status_code == 400

    def test_comps_endpoint(self):
        r = client.get("/api/property/comps", params={"bedrooms": 2, "area": "JLT"})
        assert r.status_code == 200
        assert r.json()["comparables"]

    def test_trends_endpoint(self):
        r = client.get("/api/trends", params={"area": "Downtown", "months": 6})
        assert r.status_code == 200
        assert r.json()["chart"]["labels"]

    def test_areas_and_heatmap_endpoints(self):
        assert client.get("/api/market/areas").status_code == 200
        assert client.get("/api/market/heatmap").status_code == 200
        assert client.get("/api/market/latest").status_code == 200

    def test_health(self):
        r = client.get("/health")
        assert r.status_code == 200
        assert r.json()["status"] == "ok"
