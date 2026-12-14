"""End-to-end tests for preprocessing, ML accuracy, impact ranking, and FastAPI endpoints."""

from fastapi.testclient import TestClient

from app import app, store
from src.data_generator import generate_live_plant_tables
from src.preprocessing import normalize_downtime_code, normalize_timestamp, preprocess_plant_tables


def test_timestamp_and_downtime_normalization() -> None:
    iso1 = normalize_timestamp("14/12/2026 09:15 AM")
    iso2 = normalize_timestamp("2026-12-14T03:45:00Z")
    iso3 = normalize_timestamp("Dec 14 2026 09:15")
    assert iso1.startswith("2026-12-14T09:15:00+05:30")
    assert iso2.startswith("2026-12-14T09:15:00+05:30")
    assert iso3.startswith("2026-12-14T09:15:00+05:30")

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
    assert cleaned["machine_telemetry"]["temp_c"].isna().sum() == 0
    assert cleaned["machine_telemetry"]["vibration_mms"].max() < 20.0
    assert len(features_df) == 4


def test_ml_accuracy_beats_single_sensor_baseline() -> None:
    metrics = store.model_metrics
    assert metrics["accuracy_pct"] >= 90.0
    assert metrics["roc_auc"] >= 0.94
    assert metrics["f1_score_pct"] >= 88.0
    assert metrics["single_sensor_baseline"]["accuracy_gain_pct"] > 5.0


def test_api_dashboard_escalate_and_inject_flow() -> None:
    store.reset()
    client = TestClient(app)

    res = client.get("/api/dashboard")
    assert res.status_code == 200
    data = res.json()
    assert len(data["lines"]) == 4
    assert data["kpis"]["tickets_logged"] == 0

    # Ensure lines are sorted descending by business impact priority score
    scores = [line["impact"]["priority_score_inr"] for line in data["lines"]]
    assert scores == sorted(scores, reverse=True)

    # Escalate top line as Plant Manager
    top_line_id = data["lines"][0]["line_id"]
    esc_res = client.post("/api/escalate", json={"line_id": top_line_id, "role": "plant_manager"})
    assert esc_res.status_code == 200
    esc_data = esc_res.json()
    assert esc_data["ticket"]["line_id"] == top_line_id
    assert esc_data["dashboard"]["kpis"]["tickets_logged"] == 1
    assert esc_data["dashboard"]["kpis"]["projected_downtime_avoided_h"] > 0

    # Inject live disruption on Line A
    inj_res = client.post("/api/inject-disruption", json={"preset_id": "thermal_coolant_surge"})
    assert inj_res.status_code == 200
    inj_lines = {l["line_id"]: l for l in inj_res.json()["dashboard"]["lines"]}
    assert inj_lines["LINE_A"]["prediction"]["disruption_probability_pct"] >= 60.0
    assert inj_lines["LINE_A"]["impact"]["severity"] in {"Critical", "Elevated"}

    # Reset cleanly
    reset_res = client.post("/api/reset")
    assert reset_res.status_code == 200
    assert reset_res.json()["dashboard"]["kpis"]["tickets_logged"] == 0
