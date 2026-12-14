"""Tests for chronological anomaly detection, exact trigger timing, XAI causes, and dynamic recommendations."""

from __future__ import annotations

import pandas as pd
from fastapi.testclient import TestClient

from backend.main import app
from backend.routes.anomaly_reports import SAMPLE_ABNORMAL_TIMELINE_CSV, SAMPLE_HEALTHY_TIMELINE_CSV
from src.intelligence.anomaly_timeline import analyze_dataset_anomalies
from src.intelligence.recommendations import generate_recommendations


def test_healthy_dataset_produces_zero_disruptions():
    df = pd.read_csv(pd.io.common.StringIO(SAMPLE_HEALTHY_TIMELINE_CSV))
    rep = analyze_dataset_anomalies(df, "Healthy Plant Run", "healthy_test_01")

    assert rep["summary"]["total_records"] == 10
    assert rep["summary"]["machines_monitored"] == 2
    assert rep["summary"]["abnormal_events_detected"] == 0
    assert rep["summary"]["critical_alerts"] == 0
    assert rep["summary"]["machines_operating_normally"] == 2
    assert rep["summary"]["overall_status"] == "HEALTHY"
    assert rep["anomaly_events"] == []


def test_abnormal_dataset_exact_trigger_time_and_timeline():
    df = pd.read_csv(pd.io.common.StringIO(SAMPLE_ABNORMAL_TIMELINE_CSV))
    rep = analyze_dataset_anomalies(df, "Abnormal Escalation Run", "abnormal_test_01")

    assert rep["summary"]["machines_monitored"] == 3
    assert rep["summary"]["machines_operating_normally"] == 1  # MCH-001 healthy
    assert rep["summary"]["abnormal_events_detected"] >= 2  # MCH-002 and MCH-003

    m2_events = [e for e in rep["anomaly_events"] if e["machine_id"] == "MCH-002"]
    assert len(m2_events) == 1
    ev2 = m2_events[0]

    # Exact dataset timestamps (MCH-002 transitions from 09:00 normal to 10:00 abnormal)
    assert ev2["first_abnormal_timestamp"] == "2026-11-14 10:00:00"
    assert ev2["last_normal_timestamp"] == "2026-11-14 09:00:00"
    assert ev2["last_abnormal_timestamp"] == "2026-11-14 12:00:00"
    assert ev2["severity"] == "CRITICAL"
    assert ev2["detection_timestamp"] != ev2["first_abnormal_timestamp"]
    assert len(ev2["additional_contributing_factors"]) >= 2
    assert "confirmed root cause" in ev2["confirmed_root_cause"].lower() or "unconfirmed" in ev2["confirmed_root_cause"].lower()

    tl2 = rep["machine_timelines"]["MCH-002"]
    assert len(tl2["timeline"]) == 5
    assert tl2["timeline"][0]["status"] == "Normal"
    assert tl2["timeline"][1]["status"] == "Normal"
    assert tl2["timeline"][-1]["status"] == "Critical"
    assert len(tl2["transitions"]) >= 1

    # Verify MCH-003 material shortage starts at 10:00:00 (68% < 85%)
    m3_events = [e for e in rep["anomaly_events"] if e["machine_id"] == "MCH-003"]
    assert len(m3_events) == 1
    assert m3_events[0]["first_abnormal_timestamp"] == "2026-11-14 10:00:00"


def test_recommendations_vary_by_observed_factors():
    vib_recs = generate_recommendations(
        "MCH-A",
        "CRITICAL",
        [{"category": "machine_vibration", "factor": "Vibration 66.4 RMS", "observed_value": 66.4, "unit": "RMS", "severity": "CRITICAL"}],
    )
    mat_recs = generate_recommendations(
        "LINE-B",
        "HIGH",
        [{"category": "material_shortage", "factor": "Stock 42%", "observed_value": 42.0, "unit": "%", "severity": "HIGH"}],
    )
    ok_recs = generate_recommendations("MCH-C", "LOW", [], context={"rows_analyzed": 20, "peak_risk_score": 11.2, "top_entity": "MCH-C"})

    assert vib_recs[0]["title"] != mat_recs[0]["title"] != ok_recs[0]["title"]
    assert "66.4" in vib_recs[0]["title"]
    assert "42.0" in mat_recs[0]["title"]
    assert "11.2" in ok_recs[0]["title"]


def test_anomaly_api_endpoints_end_to_end():
    with TestClient(app) as c:
        up = c.post(
            "/api/anomalies/analyze",
            data={"dataset_name": "Pytest Anomaly Timeline", "is_synthetic": "true"},
            files={"file": ("pytest_anomaly.csv", SAMPLE_ABNORMAL_TIMELINE_CSV.encode("utf-8"), "text/csv")},
        )
        assert up.status_code == 200, up.text
        body = up.json()
        ds_id = body["dataset_id"]
        rep = body["report"]
        assert rep["summary"]["abnormal_events_detected"] >= 2

        ov = c.get("/api/anomalies/overview", params={"dataset_id": ds_id})
        assert ov.status_code == 200
        assert ov.json()["selected_dataset_id"] == ds_id

        m_res = c.get(f"/api/anomalies/{ds_id}/machines/MCH-002")
        assert m_res.status_code == 200
        assert m_res.json()["events"][0]["first_abnormal_timestamp"] == "2026-11-14 10:00:00"

        alert_id = rep["anomaly_events"][0]["alert_id"]
        e_res = c.get(f"/api/anomalies/{ds_id}/events/{alert_id}")
        assert e_res.status_code == 200
        assert e_res.json()["alert_id"] == alert_id

        c.delete(f"/api/datasets/{ds_id}")
