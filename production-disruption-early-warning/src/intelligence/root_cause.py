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
        probable_factors.append(
            {
                "category": "machine_thermal",
                "factor": f"Process temperature elevated at {float(temp_k):.1f} K",
                "evidence_type": "threshold_breach",
                "severity": "HIGH" if float(temp_k) >= 316.0 else "MEDIUM",
            }
        )
        verified_breaches.append(f"Process temperature ({float(temp_k):.1f} K) exceeds 312.5 K threshold")

    vib = telemetry_or_ops.get("vibration")
    if vib is not None and float(vib) >= 48.0:
        probable_factors.append(
            {
                "category": "machine_vibration",
                "factor": f"Abnormal vibration level ({float(vib):.1f} RMS)",
                "evidence_type": "threshold_breach",
                "severity": "CRITICAL" if float(vib) >= 60.0 else "HIGH",
            }
        )
        verified_breaches.append(f"Vibration ({float(vib):.1f} RMS) exceeds normal operating limit (48.0)")

    volt = telemetry_or_ops.get("volt")
    if volt is not None and (float(volt) < 145.0 or float(volt) > 195.0):
        probable_factors.append(
            {
                "category": "machine_electrical",
                "factor": f"Supply voltage out of nominal band ({float(volt):.1f} V)",
                "evidence_type": "threshold_breach",
                "severity": "MEDIUM",
            }
        )

    hours_maint = telemetry_or_ops.get("hours_since_last_maint")
    if hours_maint is not None and float(hours_maint) >= 450.0:
        probable_factors.append(
            {
                "category": "maintenance_overdue",
                "factor": f"Maintenance overdue ({float(hours_maint):.0f} hours since last intervention)",
                "evidence_type": "operational_rule",
                "severity": "HIGH",
            }
        )

    mat_ratio = telemetry_or_ops.get("material_availability_ratio")
    if mat_ratio is not None and float(mat_ratio) < 0.90:
        probable_factors.append(
            {
                "category": "material_shortage",
                "factor": f"Material availability at {float(mat_ratio) * 100:.1f}% of required quantity",
                "evidence_type": "verified_inventory_gap",
                "severity": "CRITICAL" if float(mat_ratio) < 0.65 else "HIGH",
            }
        )
        verified_breaches.append(f"Material stock covers only {float(mat_ratio) * 100:.1f}% of shift demand")

    wf_ratio = telemetry_or_ops.get("workforce_availability_ratio")
    if wf_ratio is not None and float(wf_ratio) < 0.85:
        probable_factors.append(
            {
                "category": "workforce_shortage",
                "factor": f"Workforce availability at {float(wf_ratio) * 100:.1f}% of planned shift staffing",
                "evidence_type": "verified_staffing_gap",
                "severity": "HIGH" if float(wf_ratio) < 0.70 else "MEDIUM",
            }
        )
        verified_breaches.append(f"Shift staffing ({float(wf_ratio) * 100:.1f}%) is below 85% minimum coverage")

    defect_ppm = telemetry_or_ops.get("defect_rate_ppm")
    if defect_ppm is not None and float(defect_ppm) >= 10000.0:
        probable_factors.append(
            {
                "category": "quality_deviation",
                "factor": f"Defect rate elevated at {float(defect_ppm):,.0f} PPM",
                "evidence_type": "spc_threshold_breach",
                "severity": "HIGH" if float(defect_ppm) >= 20000.0 else "MEDIUM",
            }
        )

    oee = telemetry_or_ops.get("oee_overall")
    if oee is not None and float(oee) < 0.60:
        probable_factors.append(
            {
                "category": "production_efficiency",
                "factor": f"Line OEE depressed at {float(oee) * 100:.1f}%",
                "evidence_type": "kpi_degradation",
                "severity": "HIGH",
            }
        )

    demand_ratio = telemetry_or_ops.get("demand_pressure_ratio")
    if demand_ratio is not None and float(demand_ratio) > 1.15:
        probable_factors.append(
            {
                "category": "demand_surge",
                "factor": f"Production demand at {float(demand_ratio) * 100:.0f}% of nominal line capacity",
                "evidence_type": "capacity_overload",
                "severity": "MEDIUM",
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
