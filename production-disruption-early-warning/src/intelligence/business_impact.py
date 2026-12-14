"""Phase 6C: Transparent Business Impact Estimation Engine."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any


@dataclass
class FinancialAssumptions:
    expected_units_per_hour: float = 120.0
    contribution_margin_per_unit_usd: float = 48.0
    downtime_overhead_per_hour_usd: float = 1450.0
    scrap_cost_per_unit_usd: float = 32.0
    rework_cost_per_unit_usd: float = 14.0
    overtime_hourly_rate_usd: float = 42.0
    late_delivery_penalty_per_day_usd: float = 2800.0


def estimate_business_impact(
    disruption_probability: float,
    estimated_downtime_hours: float,
    defect_rate: float = 0.015,
    material_shortage_units: int = 0,
    material_unit_cost_usd: float = 35.0,
    workforce_deficit_workers: int = 0,
    delivery_delay_days_est: float = 0.0,
    assumptions: FinancialAssumptions | None = None,
) -> dict[str, Any]:
    """Calculate transparent, configurable financial & operational impact estimates."""
    a = assumptions or FinancialAssumptions()
    prob = max(0.0, min(1.0, float(disruption_probability)))
    dt_hours = max(0.0, float(estimated_downtime_hours))

    # Formulas
    lost_production_units = round(a.expected_units_per_hour * dt_hours, 1)
    expected_lost_units = round(lost_production_units * prob, 1)

    downtime_overhead_cost = dt_hours * a.downtime_overhead_per_hour_usd
    lost_margin_cost = lost_production_units * a.contribution_margin_per_unit_usd
    total_production_cost_impact = round((downtime_overhead_cost + lost_margin_cost) * prob, 2)

    shift_planned_units = a.expected_units_per_hour * 8.0
    est_defect_units = shift_planned_units * max(0.0, float(defect_rate))
    est_scrap_units = est_defect_units * 0.55
    est_rework_units = est_defect_units * 0.45
    scrap_and_rework_cost = round(
        est_scrap_units * a.scrap_cost_per_unit_usd + est_rework_units * a.rework_cost_per_unit_usd,
        2,
    )

    material_shortage_impact = round(max(0, material_shortage_units) * material_unit_cost_usd * 0.25, 2)

    recovery_overtime_hours = round(max(0.0, dt_hours * 1.5 + max(0, workforce_deficit_workers) * 4.0), 1)
    overtime_cost = round(recovery_overtime_hours * a.overtime_hourly_rate_usd, 2)

    delivery_delay_days = round(max(float(delivery_delay_days_est), dt_hours / 8.0), 2)
    delivery_penalty_est = round(delivery_delay_days * a.late_delivery_penalty_per_day_usd * prob, 2)

    total_estimated_impact = round(
        total_production_cost_impact
        + scrap_and_rework_cost
        + material_shortage_impact
        + overtime_cost
        + delivery_penalty_est,
        2,
    )

    return {
        "is_estimate": True,
        "estimated_downtime_hours": round(dt_hours, 2),
        "potential_lost_production_units": lost_production_units,
        "risk_adjusted_lost_units": expected_lost_units,
        "production_cost_impact_usd": total_production_cost_impact,
        "scrap_and_rework_cost_usd": scrap_and_rework_cost,
        "material_shortage_impact_usd": material_shortage_impact,
        "overtime_hours_required": recovery_overtime_hours,
        "overtime_cost_usd": overtime_cost,
        "estimated_delivery_delay_days": delivery_delay_days,
        "delivery_delay_risk_level": "HIGH" if delivery_delay_days >= 1.5 else ("MEDIUM" if delivery_delay_days >= 0.5 else "LOW"),
        "total_estimated_financial_impact_usd": total_estimated_impact,
        "assumptions_used": {
            "expected_units_per_hour": a.expected_units_per_hour,
            "contribution_margin_per_unit_usd": a.contribution_margin_per_unit_usd,
            "downtime_overhead_per_hour_usd": a.downtime_overhead_per_hour_usd,
        },
    }
