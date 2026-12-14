"""FastAPI integration tests using TestClient."""

from __future__ import annotations

from fastapi.testclient import TestClient

from backend.main import app

client = TestClient(app)


def test_health_endpoint():
    with TestClient(app) as c:
        resp = c.get("/api/health")
        assert resp.status_code == 200
        body = resp.json()
        assert body["status"] == "healthy"
        assert "machine_failure_microsoft" in body["models_loaded"]


def test_dashboard_and_operational_endpoints():
    with TestClient(app) as c:
        for path in [
            "/api/dashboard/overview",
            "/api/dashboard/business-impact",
            "/api/machines?limit=10",
            "/api/production/overview",
            "/api/predictions",
            "/api/alerts",
            "/api/recommendations",
            "/api/inventory",
            "/api/workforce",
            "/api/models/evaluation",
            "/api/simulation/scenarios",
            "/api/datasets/catalog",
        ]:
            resp = c.get(path)
            assert resp.status_code == 200, f"Endpoint {path} failed: {resp.text}"


def test_machine_detail_and_404():
    with TestClient(app) as c:
        ok = c.get("/api/machines/MS_M001")
        assert ok.status_code == 200
        assert ok.json()["machine_id"] == "MS_M001"

        not_found = c.get("/api/machines/NON_EXISTENT_999")
        assert not_found.status_code == 404


def test_prediction_analyze_and_what_if_simulation():
    with TestClient(app) as c:
        pred = c.post(
            "/api/predictions/analyze",
            json={
                "mode": "machine_telemetry",
                "entity_id": "MS_M015",
                "volt": 198.0,
                "vibration": 64.0,
                "hours_since_last_maint": 520.0,
            },
        )
        assert pred.status_code == 200
        pbody = pred.json()
        assert 0.0 <= pbody["risk_profile"]["operational_risk_score"] <= 100.0
        assert len(pbody["recommendations"]) >= 1

        sim = c.post(
            "/api/simulation/what-if",
            json={
                "line_id": "LINE-001",
                "machine_id": "MS_M015",
                "additional_downtime_hours": 4.0,
                "workforce_availability_pct": 65.0,
                "material_availability_pct": 55.0,
                "production_demand_multiplier": 1.3,
                "process_temperature_k": 322.0,
                "vibration_rms": 66.0,
            },
        )
        assert sim.status_code == 200
        sbody = sim.json()
        assert sbody["is_synthetic_simulation"] is True
        assert sbody["business_impact"]["total_estimated_financial_impact_usd"] > 0

        invalid = c.post("/api/predictions/analyze", json={"volt": -999})
        assert invalid.status_code == 422
