"""Tests for production_disruption_demo_dataset ingestion, crosswalk, unified comparison, and API."""

from __future__ import annotations

from fastapi.testclient import TestClient

from backend.main import app
from src.data.demo_pipeline import run_demo_pipeline


def test_demo_dataset_pipeline_end_to_end():
    res = run_demo_pipeline()
    assert len(res["schema_validation"]) == 9
    assert all(s["schema_valid"] and s["all_records_synthetic"] for s in res["schema_validation"])
    assert res["crosswalk_validation"]["all_passed"] is True
    assert res["unified_comparison"]["exact_match"] is True
    assert "DEMO-M03" in res["high_risk_machines"]
    assert "DEMO-M06" in res["high_risk_machines"]
    assert set(res["early_warning_scenarios"].keys()) == {"DEMO-M03", "DEMO-M06"}


def test_demo_api_endpoints():
    with TestClient(app) as c:
        ov = c.get("/api/demo/overview")
        assert ov.status_code == 200
        body = ov.json()
        assert body["unified_comparison"]["exact_match"] is True
        assert "SYNTHETIC" in body["provenance_disclaimer"]

        m03 = c.get("/api/demo/scenario/DEMO-M03")
        assert m03.status_code == 200
        assert m03.json()["asset_id"] == "DEMO-M03"

        m06 = c.get("/api/demo/scenario/DEMO-M06")
        assert m06.status_code == 200
        assert m06.json()["asset_id"] == "DEMO-M06"
