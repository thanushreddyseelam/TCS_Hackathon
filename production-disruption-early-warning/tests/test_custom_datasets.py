"""Tests for dynamic CSV dataset upload, column mapping, ML scoring, and persistence."""

from __future__ import annotations

from fastapi.testclient import TestClient

from backend.main import app


def test_custom_dataset_upload_list_get_delete():
    csv_bytes = (
        b"machine_id,datetime,volt,rotate,pressure,vibration,material_available_pct,available_workforce,planned_workforce,downtime_minutes\n"
        b"TEST-M01,2026-12-10T06:00:00,171.2,448.0,100.5,39.2,96,12,12,0\n"
        b"TEST-M02,2026-12-10T08:00:00,202.5,405.0,122.4,66.8,45,6,12,65\n"
    )
    with TestClient(app) as c:
        up = c.post(
            "/api/datasets/upload",
            data={"dataset_name": "Pytest Uploaded Batch", "is_synthetic": "true"},
            files={"file": ("pytest_sample.csv", csv_bytes, "text/csv")},
        )
        assert up.status_code == 200, up.text
        body = up.json()
        ds_id = body["dataset_id"]
        assert body["inspection"]["row_count"] == 2
        assert "volt" in body["canonical_mapping"]
        assert body["summary"]["peak_risk_score"] > 30.0
        assert len(body["recommendations"]) >= 1
        assert len(body["data_changes_needed"]) >= 1
        assert len(body["data_cleaning_summary"]) >= 1

        lst = c.get("/api/datasets")
        assert lst.status_code == 200
        assert any(d["dataset_id"] == ds_id for d in lst.json()["datasets"])

        det = c.get(f"/api/datasets/{ds_id}")
        assert det.status_code == 200
        assert det.json()["dataset_name"] == "Pytest Uploaded Batch"

        rm = c.delete(f"/api/datasets/{ds_id}")
        assert rm.status_code == 200
        assert rm.json()["deleted"] is True
