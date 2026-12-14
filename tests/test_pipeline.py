"""End-to-end tests for real-dataset preprocessing, ML accuracy, impact ranking, and API endpoints."""

from fastapi.testclient import TestClient

from app import app, store
from src.data_generator import generate_live_plant_tables
from src.preprocessing import normalize_downtime_code, normalize_timestamp, preprocess_plant_tables


def test_timestamp_and_downtime_normalization() -> None:
    assert normalize_timestamp("14/12/2026 09:15 AM").startswith("2026-12-14T09:15:00+05:30")
    assert normalize_timestamp("2026-12-14T03:45:00Z").startswith("2026-12-14T09:15:00+05:30")
    assert normalize_timestamp("Dec 14 2026 09:15").startswith("2026-12-14T09:15:00+05:30")

    assert normalize_downtime_code("mech_fail") == "Mechanical Failure"
    assert normalize_downtime_code("M-Fail") == "Mechanical Failure"
    assert normalize_downtime_code("sup_delay") == "Material Shortage"
    assert normalize_downtime_code("VoltDrop") == "Electrical/Sensor Fault"
    assert normalize_downtime_code("ScrapSpike") == "Quality/Calibration Hold"


def test_preprocessing_cleans_outliers_and_missing() -> None:
    raw = generate_live_plant_tables()
    cleaned, features_df, audit = preprocess_plant_tables(raw)

    assert audit.lines_grouped == 4
    assert audit.missing_values_imputed >= 1
    assert audit.sensor_outliers_clipped >= 1
    assert cleaned["machine_telemetry"]["process_temp_c"].isna().sum() == 0
    assert cleaned["machine_telemetry"]["vibration"].max() < 90.0
    assert len(features_df) == 4


def test_real_dataset_models_accuracy() -> None:
    metrics = store.model_metrics
    assert metrics["pdm_model"]["accuracy_pct"] >= 95.0
    assert metrics["pdm_model"]["roc_auc"] >= 0.98
    assert metrics["ai4i_model"]["accuracy_pct"] >= 97.0
    assert metrics["ai4i_model"]["roc_auc"] >= 0.96
    assert metrics["mfg005_model"]["accuracy_pct"] >= 85.0
    assert metrics["accuracy_gain_pct"] >= 15.0


def test_api_dashboard_escalate_and_inject_flow() -> None:
    store.reset()
    client = TestClient(app)

    res = client.get("/api/dashboard")
    assert res.status_code == 200
    data = res.json()
    assert len(data["lines"]) == 4
    assert data["kpis"]["tickets_logged"] == 0

    scores = [line["impact"]["priority_score_inr"] for line in data["lines"]]
    assert scores == sorted(scores, reverse=True)

    top_line_id = data["lines"][0]["line_id"]
    esc_res = client.post("/api/escalate", json={"line_id": top_line_id, "role": "plant_manager"})
    assert esc_res.status_code == 200
    esc_data = esc_res.json()
    assert esc_data["ticket"]["line_id"] == top_line_id
    assert esc_data["dashboard"]["kpis"]["tickets_logged"] == 1
    assert esc_data["dashboard"]["kpis"]["projected_downtime_avoided_h"] > 0

    inj_res = client.post("/api/inject-disruption", json={"preset_id": "weld_robot_drift"})
    assert inj_res.status_code == 200
    inj_lines = {l["line_id"]: l for l in inj_res.json()["dashboard"]["lines"]}
    assert inj_lines["LINE_D"]["prediction"]["disruption_probability_pct"] >= 55.0
    assert inj_lines["LINE_D"]["impact"]["severity"] in {"Critical", "Elevated"}

    # Test live What-If Stress Simulator endpoint on Line D
    wif_res = client.post(
        "/api/what-if",
        json={
            "line_id": "LINE_D",
            "process_temp_c": 44.5,
            "vibration": 56.0,
            "raw_buffer_hours": 1.0,
            "supplier_delay_hours": 4.0,
            "operator_note": "Loud grinding noise near bearing and urgent shortage",
        },
    )
    assert wif_res.status_code == 200
    wif_lines = {l["line_id"]: l for l in wif_res.json()["dashboard"]["lines"]}
    assert wif_lines["LINE_D"]["prediction"]["disruption_probability_pct"] >= 50.0

    reset_res = client.post("/api/reset")
    assert reset_res.status_code == 200
    assert reset_res.json()["dashboard"]["kpis"]["tickets_logged"] == 0

    for route, ns in [("/", "command"), ("/analytics", "analytics"), ("/matrix", "matrix"), ("/models", "models"), ("/dataset", "dataset")]:
        page = client.get(route)
        assert page.status_code == 200
        assert f'data-barba-namespace="{ns}"' in page.text

    # Test multiple time progression steps dynamically update Why Triggered & Impact If Ignored on risk up/down
    adv_res1 = client.post("/api/advance-time")
    assert adv_res1.status_code == 200
    assert adv_res1.json()["sim_time"] == "13:30 IST"
    b1 = next(l for l in adv_res1.json()["dashboard"]["lines"] if l["line_id"] == "LINE_B")
    assert b1["prediction"]["risk_delta_pct"] > 0
    assert "RISK INCREASED" in b1["reasoning"]["root_cause_synthesis"]

    adv_res2 = client.post("/api/advance-time")
    assert adv_res2.status_code == 200
    assert adv_res2.json()["sim_time"] == "13:45 IST"
    b2 = next(l for l in adv_res2.json()["dashboard"]["lines"] if l["line_id"] == "LINE_B")
    assert b2["prediction"]["risk_delta_pct"] < 0
    assert "RISK DECREASED" in b2["reasoning"]["root_cause_synthesis"]
    assert b1["reasoning"]["predicted_cascade"] != b2["reasoning"]["predicted_cascade"]

    # Test applying custom/edited dataset rows to live Command Center
    apply_res = client.post(
        "/api/apply-dataset-to-plant",
        json={
            "rows": [
                {
                    "timestamp": "14/12/2026 02:00 PM",
                    "line_id": "LINE_D",
                    "temp_c": 46.2,
                    "vibration_mms": 62.5,
                    "torque_nm": 71.0,
                    "raw_buffer_hours": 0.9,
                    "downtime_code": "mech_fail",
                }
            ]
        },
    )
    assert apply_res.status_code == 200
    app_lines = {l["line_id"]: l for l in apply_res.json()["dashboard"]["lines"]}
    assert app_lines["LINE_D"]["prediction"]["disruption_probability_pct"] >= 35.0

    # Test built-in sample dataset analyzer
    sample_res = client.post("/api/analyze-sample-dataset", json={"sample_id": "messy_telemetry"})
    assert sample_res.status_code == 200
    s_data = sample_res.json()
    assert s_data["summary"]["healthy_count"] > 0
    assert s_data["summary"]["abnormal_count"] > 0
    assert len(s_data["recommendations"]) >= 2

    # Test custom CSV upload analyzer
    custom_csv = "timestamp,temp_c,vibration\n2026-12-14T10:00:00Z,37.1,39.2\n2026-12-14T10:15:00Z,37.2,39.5\n2026-12-14T10:30:00Z,37.0,39.1\n2026-12-14T10:45:00Z,37.3,39.3\n2026-12-14T11:00:00Z,,95.8\n"
    up_res = client.post("/api/analyze-dataset", json={"filename": "custom_test.csv", "csv_text": custom_csv})
    assert up_res.status_code == 200
    u_data = up_res.json()
    assert u_data["summary"]["missing_imputed"] == 1
    assert u_data["summary"]["abnormal_count"] >= 1
    assert u_data["summary"]["healthy_count"] >= 1
