"""Business-Impact Prioritization & Operational KPI Engine.

Converts raw ML disruption probabilities into financial & operational priority:
    Priority Score (INR at Risk) =
        Disruption Probability * (4h Lost Output Value + SLA Delay Penalty + Scrap Risk)

Notice why this beats naive ML-only dashboards:
- A line with 65% failure probability and ₹3.1L/hr export SLA penalty ranks ABOVE
  a line with 85% probability and minimal SLA impact.
"""

from __future__ import annotations

from typing import Any
from src.data_generator import LINE_PROFILES


def score_business_impact(
    line_row: dict[str, Any],
    prediction: dict[str, Any],
    mitigation_status: str = "Active",
) -> dict[str, Any]:
    """Compute operational & financial exposure for a production line."""
    line_id = str(line_row["line_id"])
    profile = LINE_PROFILES[line_id]
    prob = float(prediction["disruption_probability"])

    # Effective stoppage horizon capped at 4 hours per incident
    expected_stoppage_h = 4.0 if prob >= 0.45 else 2.0
    hourly_output_value = profile.units_per_hour * profile.unit_value_inr
    lost_output_value = hourly_output_value * expected_stoppage_h

    # SLA penalty triggers if predicted TTD + 4h repair breaches delivery deadline
    ttd_h = float(prediction["estimated_ttd_hours"])
    sla_breach_hours = max(0.0, (expected_stoppage_h + 1.0) - max(0.5, profile.delivery_deadline_hours - ttd_h))
    if ttd_h <= profile.delivery_deadline_hours:
        sla_breach_hours = max(sla_breach_hours, 1.5 if prob >= 0.45 else 0.0)
    sla_penalty = profile.sla_penalty_per_hour_inr * sla_breach_hours

    scrap_units = profile.units_per_hour * (float(line_row["scrap_rate_pct"]) / 100.0) * expected_stoppage_h
    scrap_cost = scrap_units * profile.scrap_cost_per_unit_inr

    gross_exposure_inr = lost_output_value + sla_penalty + scrap_cost
    priority_score_inr = prob * gross_exposure_inr

    # If a mitigation action has been escalated, residual risk & exposure drop by 70%
    if mitigation_status == "Mitigating":
        priority_score_inr *= 0.30

    if mitigation_status == "Mitigating":
        severity = "Mitigating"
    elif prob >= 0.70 or priority_score_inr >= 650000:
        severity = "Critical"
    elif prob >= 0.40 or priority_score_inr >= 250000:
        severity = "Elevated"
    else:
        severity = "Nominal"

    return {
        "line_id": line_id,
        "line_name": profile.line_name,
        "process_type": profile.process_type,
        "customer_order_id": profile.customer_order_id,
        "delivery_deadline_hours": profile.delivery_deadline_hours,
        "units_per_hour": profile.units_per_hour,
        "hourly_output_value_inr": round(hourly_output_value, 0),
        "lost_output_value_inr": round(lost_output_value, 0),
        "sla_penalty_inr": round(sla_penalty, 0),
        "scrap_cost_inr": round(scrap_cost, 0),
        "sla_penalty_per_hour_inr": round(profile.sla_penalty_per_hour_inr, 0),
        "gross_exposure_inr": round(gross_exposure_inr, 0),
        "priority_score_inr": round(priority_score_inr, 0),
        "overtime_cost_4h_inr": round(profile.overtime_cost_4h_inr, 0),
        "potential_savings_inr": round(prob * gross_exposure_inr * 0.72, 0),
        "potential_downtime_saved_h": round(expected_stoppage_h * prob * 0.75, 1),
        "severity": severity,
        "mitigation_status": mitigation_status,
        "formula_breakdown": (
            f"{round(prob * 100, 1)}% risk × "
            f"(₹{lost_output_value/100000:.2f}L output + ₹{sla_penalty/100000:.2f}L SLA + ₹{scrap_cost/100000:.2f}L scrap)"
        ),
    }


def compute_plant_kpis(
    enriched_lines: list[dict[str, Any]],
    escalations: list[dict[str, Any]],
) -> dict[str, Any]:
    """Aggregate executive KPIs across all production lines and logged tickets."""
    high_risk_count = sum(
        1 for item in enriched_lines if item["impact"]["severity"] in {"Critical", "Elevated"}
    )
    revenue_at_risk = sum(
        item["impact"]["priority_score_inr"]
        for item in enriched_lines
        if item["impact"]["severity"] != "Nominal"
    )
    downtime_avoided = sum(float(t.get("downtime_avoided_h", 0.0)) for t in escalations)
    cost_saved = sum(float(t.get("cost_saved_inr", 0.0)) for t in escalations)

    return {
        "active_high_risk_lines": high_risk_count,
        "total_lines": len(enriched_lines),
        "projected_revenue_at_risk_inr": round(revenue_at_risk, 0),
        "projected_downtime_avoided_h": round(downtime_avoided, 1),
        "cost_saved_via_mitigations_inr": round(cost_saved, 0),
        "tickets_logged": len(escalations),
    }
