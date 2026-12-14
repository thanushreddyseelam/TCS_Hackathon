"""Phase 6A: Configurable Operational Risk Scoring Engine (0-100)."""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from typing import Any


@dataclass
class RiskWeights:
    ml_probability_weight: float = 0.28
    machine_condition_weight: float = 0.20
    production_impact_weight: float = 0.14
    quality_impact_weight: float = 0.12
    material_shortage_weight: float = 0.11
    workforce_constraint_weight: float = 0.09
    delivery_urgency_weight: float = 0.06

    def normalized(self) -> dict[str, float]:
        raw = asdict(self)
        total = sum(raw.values()) or 1.0
        return {k: v / total for k, v in raw.items()}


@dataclass
class RiskInput:
    ml_failure_probability: float = 0.0       # [0, 1]
    ml_disruption_probability: float = 0.0    # [0, 1]
    anomaly_score_norm: float = 0.0           # [0, 1]
    machine_health_index: float = 100.0       # [0, 100], 100 = healthy
    oee_overall: float = 0.85                 # [0, 1]
    defect_rate_ppm: float = 1500.0           # parts per million
    material_availability_ratio: float = 1.0  # available / required
    workforce_availability_ratio: float = 1.0 # available / planned
    delivery_urgency_score: float = 0.2       # [0, 1]


def classify_risk_level(score: float) -> str:
    if score >= 80.0:
        return "CRITICAL"
    if score >= 60.0:
        return "HIGH"
    if score >= 30.0:
        return "MEDIUM"
    return "LOW"


def calculate_risk_profile(
    inputs: RiskInput,
    weights: RiskWeights | None = None,
) -> dict[str, Any]:
    """Compute separate ML probability, operational risk score (0-100), and business impact score (0-100)."""
    w = (weights or RiskWeights()).normalized()

    ml_prob = max(
        0.0,
        min(1.0, max(inputs.ml_failure_probability, inputs.ml_disruption_probability)),
    )
    machine_risk = max(
        0.0,
        min(1.0, ((100.0 - inputs.machine_health_index) / 100.0) * 0.7 + inputs.anomaly_score_norm * 0.3),
    )
    production_risk = max(0.0, min(1.0, (0.85 - inputs.oee_overall) / 0.65))
    quality_risk = max(0.0, min(1.0, inputs.defect_rate_ppm / 30000.0))
    material_risk = max(0.0, min(1.0, (1.0 - inputs.material_availability_ratio) / 0.60))
    workforce_risk = max(0.0, min(1.0, (1.0 - inputs.workforce_availability_ratio) / 0.45))
    urgency_risk = max(0.0, min(1.0, inputs.delivery_urgency_score))

    components = {
        "ml_probability_component": round(ml_prob * 100.0, 2),
        "machine_condition_component": round(machine_risk * 100.0, 2),
        "production_impact_component": round(production_risk * 100.0, 2),
        "quality_impact_component": round(quality_risk * 100.0, 2),
        "material_shortage_component": round(material_risk * 100.0, 2),
        "workforce_constraint_component": round(workforce_risk * 100.0, 2),
        "delivery_urgency_component": round(urgency_risk * 100.0, 2),
    }

    weighted_score = 100.0 * (
        w["ml_probability_weight"] * ml_prob
        + w["machine_condition_weight"] * machine_risk
        + w["production_impact_weight"] * production_risk
        + w["quality_impact_weight"] * quality_risk
        + w["material_shortage_weight"] * material_risk
        + w["workforce_constraint_weight"] * workforce_risk
        + w["delivery_urgency_weight"] * urgency_risk
    )
    operational_risk_score = round(max(0.0, min(100.0, weighted_score)), 2)

    # Distinct business impact score (focusing on throughput, quality, material, and delivery criticality)
    business_impact_score = round(
        max(
            0.0,
            min(
                100.0,
                100.0
                * (
                    0.30 * production_risk
                    + 0.25 * material_risk
                    + 0.20 * urgency_risk
                    + 0.15 * quality_risk
                    + 0.10 * workforce_risk
                ),
            ),
        ),
        2,
    )

    return {
        "ml_predicted_probability": round(ml_prob, 4),
        "operational_risk_score": operational_risk_score,
        "business_impact_score": business_impact_score,
        "risk_level": classify_risk_level(operational_risk_score),
        "weights_applied": {k: round(v, 4) for k, v in w.items()},
        "indicator_breakdown": components,
    }
