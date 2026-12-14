"""What-If Simulation and 5 Live Demo Scenario Replay Engine."""

from __future__ import annotations

from typing import Any

import numpy as np

from backend.services.data_loader import get_datastore
from backend.services.impact_service import compute_impact
from backend.services.prediction_service import analyze_single_prediction
from backend.services.recommendation_service import get_actions
from backend.services.risk_service import score_operational_risk
from src.intelligence.root_cause import analyze_root_causes


DEMO_SCENARIOS: list[dict[str, Any]] = [
    {
        "scenario_id": 1,
        "name": "Gradual Thermal Drift & Bearing Wear",
        "category": "Machine Failure Early Warning",
        "entity_id": "MS_M015",
        "line_id": "LINE-004",
        "is_synthetic": True,
        "description": "Process temperature rises steadily from 309 K to 325 K with rising vibration and overdue PM.",
    },
    {
        "scenario_id": 2,
        "name": "Critical Material Stockout & Supplier Delay",
        "category": "Material Shortage",
        "entity_id": "LINE-007",
        "line_id": "LINE-007",
        "is_synthetic": True,
        "description": "Primary supplier shipment delayed by 4 days, dropping available stock to 42% of shift demand.",
    },
    {
        "scenario_id": 3,
        "name": "Shift Workforce Absenteeism Spike",
        "category": "Workforce Constraint",
        "entity_id": "LINE-012",
        "line_id": "LINE-012",
        "is_synthetic": True,
        "description": "Unplanned shift absences cut operator headcount to 58% of plan on high-speed assembly line.",
    },
    {
        "scenario_id": 4,
        "name": "SPC Quality Drift & Defect Surge",
        "category": "Quality Deviation",
        "entity_id": "LINE-019",
        "line_id": "LINE-019",
        "is_synthetic": True,
        "description": "Tool wear and torque variance push defect rate above 48,000 PPM with SPC out-of-control alerts.",
    },
    {
        "scenario_id": 5,
        "name": "Multi-Disruption Compounding Crisis",
        "category": "Simultaneous Disruptions",
        "entity_id": "LINE-001",
        "line_id": "LINE-001",
        "is_synthetic": True,
        "description": "Thermal overload, abnormal vibration, 45% material deficit, 60% staffing, and 1.4x rush demand.",
    },
]


def run_what_if(req: dict[str, Any]) -> dict[str, Any]:
    ds = get_datastore()
    line_id = req.get("line_id", "LINE-001")
    machine_id = req.get("machine_id", "MS_M015")
    add_dt = float(req.get("additional_downtime_hours", 1.5))
    wf_ratio = float(req.get("workforce_availability_pct", 92.0)) / 100.0
    mat_ratio = float(req.get("material_availability_pct", 95.0)) / 100.0
    demand_mult = float(req.get("production_demand_multiplier", 1.0))
    proc_temp_k = float(req.get("process_temperature_k", 310.5))
    vib_rms = float(req.get("vibration_rms", 41.0))
    hours_maint = float(req.get("hours_since_last_maint", 220.0))

    # Baseline line metrics from real MFG-005
    line_hist = ds.mfg_ops[ds.mfg_ops["line_id"] == line_id]
    if line_hist.empty:
        line_hist = ds.mfg_ops
    latest_line = line_hist.iloc[-1]
    base_planned_qty = float(latest_line["planned_production_quantity"]) * demand_mult
    base_oee = float(line_hist["oee_overall"].tail(5).mean())
    base_uph = float(line_hist["throughput_rate_design_uph"].mean())

    # Evaluate machine failure model under simulated telemetry conditions
    mach_res = analyze_single_prediction(
        {
            "mode": "machine_telemetry",
            "entity_id": machine_id,
            "vibration": vib_rms,
            "hours_since_last_maint": hours_maint,
            "process_temperature_k": proc_temp_k,
            "material_availability_ratio": mat_ratio,
            "workforce_availability_ratio": wf_ratio,
            "oee_overall": base_oee,
            "estimated_downtime_hours": add_dt,
        }
    )

    # Evaluate production disruption model under modified line parameters
    line_res = analyze_single_prediction(
        {
            "mode": "production_line",
            "entity_id": line_id,
            "oee_overall": max(0.15, base_oee * min(1.0, wf_ratio) * min(1.0, mat_ratio)),
            "workforce_availability_ratio": wf_ratio,
            "material_availability_ratio": mat_ratio,
            "demand_pressure_ratio": demand_mult,
            "process_temperature_k": proc_temp_k,
            "vibration": vib_rms,
            "estimated_downtime_hours": add_dt,
        }
    )

    # Combine probabilities transparently
    thermal_stress = max(0.0, (proc_temp_k - 312.0) / 18.0)
    combined_prob = float(
        np.clip(
            max(
                mach_res["risk_profile"]["ml_predicted_probability"],
                line_res["risk_profile"]["ml_predicted_probability"],
            )
            + 0.25 * thermal_stress
            + 0.20 * max(0.0, 1.0 - mat_ratio)
            + 0.15 * max(0.0, 1.0 - wf_ratio),
            0.02,
            0.99,
        )
    )

    effective_dt = round(add_dt + combined_prob * 4.5 + max(0.0, 1.0 - mat_ratio) * 6.0, 2)
    risk = score_operational_risk(
        ml_failure_probability=mach_res["risk_profile"]["ml_predicted_probability"],
        ml_disruption_probability=combined_prob,
        anomaly_score_norm=mach_res["anomaly"]["anomaly_score_norm"],
        machine_health_index=max(10.0, mach_res["machine_health_index"] - thermal_stress * 30.0),
        oee_overall=max(0.15, base_oee - (effective_dt / 24.0) * 0.4),
        defect_rate_ppm=float(latest_line["defect_rate_ppm"]) * (1.0 + thermal_stress),
        material_availability_ratio=mat_ratio,
        workforce_availability_ratio=wf_ratio,
        delivery_urgency_score=min(1.0, max(0.15, (demand_mult - 0.7) / 0.9)),
    )

    impact = compute_impact(
        disruption_probability=combined_prob,
        estimated_downtime_hours=effective_dt,
        defect_rate=(float(latest_line["defect_rate_ppm"]) / 1_000_000.0) * (1.0 + thermal_stress),
        material_shortage_units=int(max(0.0, (1.0 - mat_ratio) * base_planned_qty)),
        workforce_deficit_workers=int(max(0.0, (1.0 - wf_ratio) * float(latest_line["operator_headcount_planned"]))),
        expected_units_per_hour=max(20.0, base_uph),
    )

    projected_qty = max(0, int(round(base_planned_qty - impact["risk_adjusted_lost_units"])))
    root_cause = analyze_root_causes(
        f"{line_id} / {machine_id}",
        {
            "process_temperature_k": proc_temp_k,
            "vibration": vib_rms,
            "hours_since_last_maint": hours_maint,
            "material_availability_ratio": mat_ratio,
            "workforce_availability_ratio": wf_ratio,
            "demand_pressure_ratio": demand_mult,
            "oee_overall": base_oee,
        },
        line_res["root_cause_analysis"]["shap_top_features"],
    )
    recs = get_actions(line_id, risk["risk_level"], root_cause["probable_contributing_factors"])

    return {
        "simulation_type": "WHAT_IF_ANALYSIS",
        "is_synthetic_simulation": True,
        "line_id": line_id,
        "machine_id": machine_id,
        "baseline_planned_quantity": int(round(base_planned_qty)),
        "projected_production_quantity": projected_qty,
        "disruption_probability": round(combined_prob, 4),
        "projected_downtime_hours": effective_dt,
        "risk_profile": risk,
        "business_impact": impact,
        "root_cause_analysis": root_cause,
        "recommendations": recs,
    }


def replay_demo_scenario(scenario_id: int, step: int = 5) -> dict[str, Any]:
    """Generate step-by-step live replay (step 1..10) for one of the 5 hackathon scenarios."""
    frac = max(0.1, min(1.0, step / 10.0))
    meta = next((s for s in DEMO_SCENARIOS if s["scenario_id"] == scenario_id), DEMO_SCENARIOS[0])

    # Progressive trajectory parameters by scenario
    params: dict[str, Any] = {
        "line_id": meta["line_id"],
        "machine_id": meta["entity_id"] if meta["entity_id"].startswith("MS_") else "MS_M015",
        "additional_downtime_hours": 0.5,
        "workforce_availability_pct": 96.0,
        "material_availability_pct": 100.0,
        "production_demand_multiplier": 1.0,
        "process_temperature_k": 309.5,
        "vibration_rms": 39.5,
        "hours_since_last_maint": 180.0,
    }

    if scenario_id == 1:
        params["process_temperature_k"] = round(309.0 + 17.5 * frac, 2)
        params["vibration_rms"] = round(39.0 + 29.0 * frac, 2)
        params["hours_since_last_maint"] = round(200.0 + 420.0 * frac, 1)
        params["additional_downtime_hours"] = round(0.5 + 4.5 * frac, 2)
    elif scenario_id == 2:
        params["material_availability_pct"] = round(102.0 - 62.0 * frac, 1)
        params["additional_downtime_hours"] = round(0.5 + 5.5 * frac, 2)
    elif scenario_id == 3:
        params["workforce_availability_pct"] = round(98.0 - 42.0 * frac, 1)
        params["additional_downtime_hours"] = round(0.5 + 3.5 * frac, 2)
    elif scenario_id == 4:
        params["process_temperature_k"] = round(310.0 + 9.0 * frac, 2)
        params["vibration_rms"] = round(42.0 + 16.0 * frac, 2)
        params["additional_downtime_hours"] = round(0.5 + 3.0 * frac, 2)
    elif scenario_id == 5:
        params["process_temperature_k"] = round(310.0 + 16.5 * frac, 2)
        params["vibration_rms"] = round(40.0 + 36.0 * frac, 2)
        params["material_availability_pct"] = round(96.0 - 56.0 * frac, 1)
        params["workforce_availability_pct"] = round(95.0 - 38.0 * frac, 1)
        params["production_demand_multiplier"] = round(1.0 + 0.42 * frac, 2)
        params["hours_since_last_maint"] = round(260.0 + 420.0 * frac, 1)
        params["additional_downtime_hours"] = round(1.0 + 7.5 * frac, 2)

    sim_result = run_what_if(params)
    # Build 10-step telemetry progression curve for chart visualization
    trajectory = []
    for s in range(1, step + 1):
        f = s / 10.0
        trajectory.append(
            {
                "step": f"T+{s*10}m",
                "temperature_k": round(309.0 + (params["process_temperature_k"] - 309.0) * (f / frac), 2),
                "vibration_rms": round(39.0 + (params["vibration_rms"] - 39.0) * (f / frac), 2),
                "risk_score": round(min(99.0, 22.0 + (sim_result["risk_profile"]["operational_risk_score"] - 22.0) * (f / frac)), 1),
            }
        )

    sim_result["scenario"] = meta
    sim_result["step"] = step
    sim_result["inputs_used"] = params
    sim_result["trajectory"] = trajectory
    return sim_result
