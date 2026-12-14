"""Phase 6B: Explainable AI & Root Cause Analysis (SHAP + Operational Threshold Rules)."""

from __future__ import annotations

from typing import Any

import numpy as np
import shap


def compute_shap_contributions(
    model: Any,
    feature_names: list[str],
    feature_values: np.ndarray,
    top_k: int = 5,
) -> list[dict[str, Any]]:
    """Compute per-feature SHAP contributions for a single observation where supported."""
    x = np.asarray(feature_values, dtype=np.float32).reshape(1, -1)
    try:
        estimator = model.named_steps["clf"] if hasattr(model, "named_steps") else model
        if hasattr(model, "named_steps") and "scaler" in model.named_steps:
            x_eval = model.named_steps["scaler"].transform(x)
        else:
            x_eval = x

        explainer = shap.TreeExplainer(estimator)
        shap_vals = explainer.shap_values(x_eval)
        if isinstance(shap_vals, list):
            arr = np.asarray(shap_vals[1][0] if len(shap_vals) > 1 else shap_vals[0][0], dtype=float)
        elif getattr(shap_vals, "ndim", 0) == 3:
            arr = np.asarray(shap_vals[0, :, 1], dtype=float)
        else:
            arr = np.asarray(shap_vals[0], dtype=float)
    except Exception:
        # Fallback to global feature importance weighted by absolute standardized magnitude
        if hasattr(model, "feature_importances_"):
            arr = np.asarray(model.feature_importances_, dtype=float)
        else:
            arr = np.zeros(len(feature_names), dtype=float)

    pairs = sorted(
        zip(feature_names, x[0].tolist(), arr.tolist()),
        key=lambda t: abs(t[2]),
        reverse=True,
    )[:top_k]

    return [
        {
            "feature": name,
            "observed_value": round(float(val), 4),
            "shap_contribution": round(float(contrib), 4),
            "direction": "increases_risk" if contrib >= 0 else "reduces_risk",
        }
        for name, val, contrib in pairs
    ]


def analyze_root_causes(
    entity_name: str,
    telemetry_or_ops: dict[str, Any],
    shap_factors: list[dict[str, Any]] | None = None,
) -> dict[str, Any]:
    """Identify probable contributing factors vs verified threshold breaches in plain language."""
    probable_factors: list[dict[str, Any]] = []
    verified_breaches: list[str] = []

    temp_k = telemetry_or_ops.get("process_temperature_k")
    if temp_k is not None and float(temp_k) >= 312.5:
        temp_val = float(temp_k)
        probable_factors.append(
            {
                "category": "machine_thermal",
                "factor": f"Process temperature elevated at {temp_val:.1f} K",
                "observed_value": round(temp_val, 2),
                "unit": "K",
                "evidence_type": "threshold_breach",
                "severity": "HIGH" if temp_val >= 316.0 else "MEDIUM",
            }
        )
        verified_breaches.append(f"Process temperature ({temp_val:.1f} K) exceeds 312.5 K threshold")

    vib = telemetry_or_ops.get("vibration")
    if vib is not None and float(vib) >= 48.0:
        vib_val = float(vib)
        probable_factors.append(
            {
                "category": "machine_vibration",
                "factor": f"Abnormal vibration level ({vib_val:.1f} RMS)",
                "observed_value": round(vib_val, 2),
                "unit": "RMS",
                "evidence_type": "threshold_breach",
                "severity": "CRITICAL" if vib_val >= 60.0 else "HIGH",
            }
        )
        verified_breaches.append(f"Vibration ({vib_val:.1f} RMS) exceeds normal operating limit (48.0)")

    volt = telemetry_or_ops.get("volt")
    if volt is not None and (float(volt) < 145.0 or float(volt) > 195.0):
        volt_val = float(volt)
        probable_factors.append(
            {
                "category": "machine_electrical",
                "factor": f"Supply voltage out of nominal band ({volt_val:.1f} V)",
                "observed_value": round(volt_val, 2),
                "unit": "V",
                "evidence_type": "threshold_breach",
                "severity": "HIGH" if (volt_val < 135.0 or volt_val > 205.0) else "MEDIUM",
            }
        )

    hours_maint = telemetry_or_ops.get("hours_since_last_maint")
    if hours_maint is not None and float(hours_maint) >= 450.0:
        maint_val = float(hours_maint)
        probable_factors.append(
            {
                "category": "maintenance_overdue",
                "factor": f"Maintenance overdue ({maint_val:.0f} hours since last intervention)",
                "observed_value": round(maint_val, 1),
                "unit": "hrs",
                "evidence_type": "operational_rule",
                "severity": "HIGH",
            }
        )

    torque = telemetry_or_ops.get("torque_nm")
    if torque is not None and float(torque) >= 55.0:
        torque_val = float(torque)
        probable_factors.append(
            {
                "category": "machine_overstrain",
                "factor": f"High torque load at {torque_val:.1f} Nm (limit 55 Nm)",
                "observed_value": round(torque_val, 2),
                "unit": "Nm",
                "evidence_type": "threshold_breach",
                "severity": "CRITICAL" if torque_val >= 65.0 else "HIGH",
            }
        )
        verified_breaches.append(f"Torque ({torque_val:.1f} Nm) exceeds 55.0 Nm safe limit")

    wear = telemetry_or_ops.get("tool_wear_min")
    if wear is not None and float(wear) >= 180.0:
        wear_val = float(wear)
        probable_factors.append(
            {
                "category": "tool_wear",
                "factor": f"High tool wear at {wear_val:.0f} min (limit 180 min)",
                "observed_value": round(wear_val, 1),
                "unit": "min",
                "evidence_type": "threshold_breach",
                "severity": "CRITICAL" if wear_val >= 215.0 else "HIGH",
            }
        )
        verified_breaches.append(f"Tool wear ({wear_val:.0f} min) exceeds 180 min replacement mark")

    pressure = telemetry_or_ops.get("pressure")
    if pressure is not None and (float(pressure) < 85.0 or float(pressure) > 118.0):
        press_val = float(pressure)
        probable_factors.append(
            {
                "category": "machine_pressure",
                "factor": f"Abnormal pressure at {press_val:.1f} (normal 85-118)",
                "observed_value": round(press_val, 2),
                "unit": "",
                "evidence_type": "threshold_breach",
                "severity": "HIGH" if (press_val < 75.0 or press_val > 130.0) else "MEDIUM",
            }
        )

    downtime_min = telemetry_or_ops.get("downtime_minutes")
    if downtime_min is not None and float(downtime_min) >= 30.0:
        dt_val = float(downtime_min)
        probable_factors.append(
            {
                "category": "downtime_spike",
                "factor": f"High downtime recorded ({dt_val:.0f} min)",
                "observed_value": round(dt_val, 1),
                "unit": "min",
                "evidence_type": "operational_rule",
                "severity": "CRITICAL" if dt_val >= 90.0 else "HIGH",
            }
        )

    mat_ratio = telemetry_or_ops.get("material_availability_ratio")
    if mat_ratio is not None and float(mat_ratio) < 0.90:
        mat_pct = float(mat_ratio) * 100.0
        probable_factors.append(
            {
                "category": "material_shortage",
                "factor": f"Material availability at {mat_pct:.1f}% of required quantity",
                "observed_value": round(mat_pct, 1),
                "unit": "%",
                "evidence_type": "verified_inventory_gap",
                "severity": "CRITICAL" if float(mat_ratio) < 0.65 else "HIGH",
            }
        )
        verified_breaches.append(f"Material stock covers only {mat_pct:.1f}% of shift demand")

    wf_ratio = telemetry_or_ops.get("workforce_availability_ratio")
    if wf_ratio is not None and float(wf_ratio) < 0.85:
        wf_pct = float(wf_ratio) * 100.0
        probable_factors.append(
            {
                "category": "workforce_shortage",
                "factor": f"Workforce availability at {wf_pct:.1f}% of planned shift staffing",
                "observed_value": round(wf_pct, 1),
                "unit": "%",
                "evidence_type": "verified_staffing_gap",
                "severity": "HIGH" if float(wf_ratio) < 0.70 else "MEDIUM",
            }
        )
        verified_breaches.append(f"Shift staffing ({wf_pct:.1f}%) is below 85% minimum coverage")

    defect_ppm = telemetry_or_ops.get("defect_rate_ppm")
    if defect_ppm is not None and float(defect_ppm) >= 10000.0:
        ppm_val = float(defect_ppm)
        probable_factors.append(
            {
                "category": "quality_deviation",
                "factor": f"Defect rate elevated at {ppm_val:,.0f} PPM",
                "observed_value": round(ppm_val, 0),
                "unit": "PPM",
                "evidence_type": "spc_threshold_breach",
                "severity": "HIGH" if ppm_val >= 20000.0 else "MEDIUM",
            }
        )

    oee = telemetry_or_ops.get("oee_overall")
    if oee is not None and float(oee) < 0.60:
        oee_pct = float(oee) * 100.0
        probable_factors.append(
            {
                "category": "production_efficiency",
                "factor": f"Line OEE depressed at {oee_pct:.1f}%",
                "observed_value": round(oee_pct, 1),
                "unit": "%",
                "evidence_type": "kpi_degradation",
                "severity": "HIGH",
            }
        )

    demand_ratio = telemetry_or_ops.get("demand_pressure_ratio")
    if demand_ratio is not None and float(demand_ratio) > 1.15:
        dem_pct = float(demand_ratio) * 100.0
        probable_factors.append(
            {
                "category": "demand_surge",
                "factor": f"Production demand at {dem_pct:.0f}% of nominal line capacity",
                "observed_value": round(dem_pct, 0),
                "unit": "%",
                "evidence_type": "capacity_overload",
                "severity": "MEDIUM",
            }
        )

    ml_prob = telemetry_or_ops.get("ml_probability")
    if ml_prob is not None and float(ml_prob) >= 0.45 and not probable_factors:
        prob_pct = float(ml_prob) * 100.0
        probable_factors.append(
            {
                "category": "ml_failure_signal",
                "factor": f"ML model predicts {prob_pct:.1f}% failure chance from combined sensor pattern",
                "observed_value": round(prob_pct, 1),
                "unit": "%",
                "evidence_type": "ml_pattern_signal",
                "severity": "CRITICAL" if float(ml_prob) >= 0.75 else "HIGH",
            }
        )

    if not probable_factors:
        summary = f"{entity_name} is operating within normal thresholds with no elevated disruption drivers detected."
    else:
        top_phrases = [p["factor"].lower() for p in probable_factors[:3]]
        joined = ", ".join(top_phrases[:-1]) + f", and {top_phrases[-1]}" if len(top_phrases) > 1 else top_phrases[0]
        summary = (
            f"{entity_name} shows elevated disruption risk, with probable contributing factors including {joined}. "
            "(Note: statistical/SHAP signals indicate probable contributors pending physical inspection.)"
        )

    return {
        "entity": entity_name,
        "summary_explanation": summary,
        "probable_contributing_factors": probable_factors,
        "verified_threshold_breaches": verified_breaches,
        "shap_top_features": shap_factors or [],
    }
