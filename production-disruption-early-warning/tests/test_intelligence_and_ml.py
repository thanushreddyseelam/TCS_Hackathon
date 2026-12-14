"""Tests for trained ML models, risk scoring, root cause, business impact, and recommendations."""

from __future__ import annotations

from pathlib import Path

import joblib
import numpy as np
import pandas as pd

from src.intelligence.business_impact import estimate_business_impact
from src.intelligence.recommendations import generate_recommendations
from src.intelligence.risk_scoring import RiskInput, calculate_risk_profile
from src.intelligence.root_cause import analyze_root_causes

PROJECT_ROOT = Path(__file__).resolve().parents[1]


def test_trained_models_load_and_predict_valid_probabilities():
    models_dir = PROJECT_ROOT / "models"
    for fname in [
        "machine_failure_microsoft.joblib",
        "machine_failure_ai4i.joblib",
        "production_disruption.joblib",
        "quality_deviation.joblib",
    ]:
        art = joblib.load(models_dir / fname)
        n_feats = len(art["features"])
        sample = np.zeros((2, n_feats), dtype=np.float32)
        probs = art["model"].predict_proba(sample)[:, 1]
        assert len(probs) == 2
        assert np.all((probs >= 0.0) & (probs <= 1.0))


def test_risk_scoring_bounds_and_separation():
    low = calculate_risk_profile(RiskInput(ml_failure_probability=0.05, machine_health_index=95.0, oee_overall=0.85))
    high = calculate_risk_profile(
        RiskInput(
            ml_failure_probability=0.92,
            machine_health_index=25.0,
            oee_overall=0.45,
            defect_rate_ppm=28000.0,
            material_availability_ratio=0.45,
            workforce_availability_ratio=0.58,
            delivery_urgency_score=0.95,
        )
    )
    assert 0.0 <= low["operational_risk_score"] <= 100.0
    assert 0.0 <= high["operational_risk_score"] <= 100.0
    assert low["risk_level"] == "LOW"
    assert high["risk_level"] in {"HIGH", "CRITICAL"}
    assert high["operational_risk_score"] > low["operational_risk_score"]
    assert "ml_predicted_probability" in high and "business_impact_score" in high


def test_business_impact_transparency_and_non_negative():
    res = estimate_business_impact(
        disruption_probability=0.75,
        estimated_downtime_hours=4.0,
        defect_rate=0.03,
        material_shortage_units=150,
        workforce_deficit_workers=2,
    )
    assert res["is_estimate"] is True
    assert res["potential_lost_production_units"] == 480.0
    assert res["total_estimated_financial_impact_usd"] > 0.0


def test_root_cause_and_recommendations():
    rc = analyze_root_causes(
        "LINE-004",
        {"vibration": 68.0, "material_availability_ratio": 0.55, "workforce_availability_ratio": 0.65},
    )
    assert len(rc["probable_contributing_factors"]) >= 3
    recs = generate_recommendations("LINE-004", "CRITICAL", rc["probable_contributing_factors"])
    assert len(recs) >= 3
    assert any(r["priority"] == "CRITICAL" for r in recs)


def test_model_comparison_csv_exists():
    df = pd.read_csv(PROJECT_ROOT / "models" / "model_comparison.csv")
    assert len(df) >= 10
    assert set(["task", "algorithm", "roc_auc", "f1_score"]).issubset(df.columns)
