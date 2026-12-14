"""Risk scoring service wrapping the core intelligence engine."""

from __future__ import annotations

from typing import Any

from src.intelligence.risk_scoring import RiskInput, RiskWeights, calculate_risk_profile


def score_operational_risk(
    ml_failure_probability: float = 0.0,
    ml_disruption_probability: float = 0.0,
    anomaly_score_norm: float = 0.0,
    machine_health_index: float = 100.0,
    oee_overall: float = 0.85,
    defect_rate_ppm: float = 1500.0,
    material_availability_ratio: float = 1.0,
    workforce_availability_ratio: float = 1.0,
    delivery_urgency_score: float = 0.2,
    weights: RiskWeights | None = None,
) -> dict[str, Any]:
    return calculate_risk_profile(
        RiskInput(
            ml_failure_probability=ml_failure_probability,
            ml_disruption_probability=ml_disruption_probability,
            anomaly_score_norm=anomaly_score_norm,
            machine_health_index=machine_health_index,
            oee_overall=oee_overall,
            defect_rate_ppm=defect_rate_ppm,
            material_availability_ratio=material_availability_ratio,
            workforce_availability_ratio=workforce_availability_ratio,
            delivery_urgency_score=delivery_urgency_score,
        ),
        weights=weights,
    )
