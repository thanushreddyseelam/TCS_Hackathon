"""Unified ML inference, SHAP explainability, risk scoring, and impact service."""

from __future__ import annotations

from typing import Any

import numpy as np
import pandas as pd

from backend.services.anomaly_service import score_telemetry_anomaly
from backend.services.data_loader import get_datastore
from backend.services.impact_service import compute_impact
from backend.services.recommendation_service import get_actions
from backend.services.risk_service import score_operational_risk
from src.intelligence.root_cause import analyze_root_causes, compute_shap_contributions


def predict_machine_telemetry_batch(df: pd.DataFrame) -> pd.DataFrame:
    ds = get_datastore()
    art = ds.models["machine_failure_microsoft"]
    anom_art = ds.models["anomaly_detector"]

    X = df[art["features"]].to_numpy(dtype=np.float32)
    probs = art["model"].predict_proba(X)[:, 1]

    X_anom = anom_art["scaler"].transform(df[anom_art["features"]].to_numpy(dtype=np.float32))
    raw_anom = -anom_art["model"].decision_function(X_anom)
    anom_norm = np.clip((raw_anom + 0.15) / 0.35, 0.0, 1.0)
    anom_flag = (anom_art["model"].predict(X_anom) == -1) | (np.max(np.abs(X_anom), axis=1) > 3.0)

    out = df.copy()
    out["failure_probability"] = np.round(probs, 4)
    out["anomaly_score"] = np.round(anom_norm, 4)
    out["is_anomaly"] = anom_flag.astype(bool)
    out["machine_health_index"] = np.round(np.clip(100.0 * (1.0 - 0.65 * probs - 0.35 * anom_norm), 5.0, 99.5), 2)
    return out


def analyze_single_prediction(payload: dict[str, Any]) -> dict[str, Any]:
    ds = get_datastore()
    mode = payload.get("mode", "machine_telemetry")
    entity_id = payload.get("entity_id", "ENTITY-001")

    if mode == "machine_telemetry":
        art = ds.models["machine_failure_microsoft"]
        feats = art["features"]
        # Map scalar payload into causal feature vector (assuming steady recent baseline unless deltas supplied)
        fmap = {
            "volt": float(payload.get("volt", 170.0)),
            "rotate": float(payload.get("rotate", 445.0)),
            "pressure": float(payload.get("pressure", 102.0)),
            "vibration": float(payload.get("vibration", 42.0)),
            "error_count_24h": float(payload.get("error_count_24h", 0.0)),
            "error_count_48h": float(payload.get("error_count_48h", 0.0)),
            "hours_since_last_maint": float(payload.get("hours_since_last_maint", 180.0)),
            "age": float(payload.get("machine_age", 10.0)),
            "model_code": float(payload.get("model_code", 2)),
        }
        # Baseline nominal values for delta calculation
        baselines = {"volt": 170.8, "rotate": 446.6, "pressure": 100.8, "vibration": 40.4}
        vec = []
        for f in feats:
            if f in fmap:
                vec.append(fmap[f])
            elif f.endswith("_mean_6h") or f.endswith("_mean_24h"):
                base_col = f.split("_mean_")[0]
                vec.append(fmap.get(base_col, 0.0))
            elif f.endswith("_std_6h") or f.endswith("_std_24h"):
                vec.append(3.5)
            elif f.endswith("_delta_24h"):
                base_col = f.split("_delta_")[0]
                vec.append(fmap.get(base_col, 0.0) - baselines.get(base_col, 0.0))
            else:
                vec.append(0.0)
        x_arr = np.array([vec], dtype=np.float32)
        prob = float(art["model"].predict_proba(x_arr)[0, 1])
        anom_input = {
            "volt": fmap["volt"],
            "rotate": fmap["rotate"],
            "pressure": fmap["pressure"],
            "vibration": fmap["vibration"],
            "volt_delta_24h": fmap["volt"] - baselines["volt"],
            "rotate_delta_24h": fmap["rotate"] - baselines["rotate"],
            "pressure_delta_24h": fmap["pressure"] - baselines["pressure"],
            "vibration_delta_24h": fmap["vibration"] - baselines["vibration"],
            "volt_std_6h": 3.5,
            "rotate_std_6h": 15.0,
            "pressure_std_6h": 4.0,
            "vibration_std_6h": 3.0,
            "error_count_24h": fmap["error_count_24h"],
        }
        anom = score_telemetry_anomaly(anom_input)
        health = round(max(5.0, min(99.5, 100.0 * (1.0 - 0.65 * prob - 0.35 * anom["anomaly_score_norm"]))), 2)
        shap_factors = compute_shap_contributions(art["model"], feats, x_arr[0], top_k=5)
        ops_context = {
            "vibration": fmap["vibration"],
            "volt": fmap["volt"],
            "hours_since_last_maint": fmap["hours_since_last_maint"],
            "process_temperature_k": payload.get("process_temperature_k"),
            "material_availability_ratio": payload.get("material_availability_ratio", 1.0),
            "workforce_availability_ratio": payload.get("workforce_availability_ratio", 1.0),
            "defect_rate_ppm": payload.get("defect_rate_ppm", 2000.0),
            "oee_overall": payload.get("oee_overall", 0.78),
        }
        risk = score_operational_risk(
            ml_failure_probability=prob,
            anomaly_score_norm=anom["anomaly_score_norm"],
            machine_health_index=health,
            oee_overall=float(payload.get("oee_overall", 0.78)),
            defect_rate_ppm=float(payload.get("defect_rate_ppm", 2000.0)),
            material_availability_ratio=float(payload.get("material_availability_ratio", 1.0)),
            workforce_availability_ratio=float(payload.get("workforce_availability_ratio", 1.0)),
        )
        root_cause = analyze_root_causes(entity_id, ops_context, shap_factors)
        dt_hours = float(payload.get("estimated_downtime_hours", max(0.5, prob * 8.0)))
        impact = compute_impact(
            disruption_probability=risk["ml_predicted_probability"],
            estimated_downtime_hours=dt_hours,
            defect_rate=float(payload.get("defect_rate_ppm", 2000.0)) / 1_000_000.0,
        )
        recs = get_actions(entity_id, risk["risk_level"], root_cause["probable_contributing_factors"])
        return {
            "entity_id": entity_id,
            "mode": mode,
            "model_used": art["algorithm"],
            "anomaly": anom,
            "machine_health_index": health,
            "risk_profile": risk,
            "root_cause_analysis": root_cause,
            "business_impact": impact,
            "recommendations": recs,
        }

    if mode == "ai4i_process":
        art = ds.models["machine_failure_ai4i"]
        feats = art["features"]
        air_k = float(payload.get("air_temperature_k", 300.0))
        proc_k = float(payload.get("process_temperature_k", 310.0))
        rpm = float(payload.get("rotational_speed_rpm", 1500.0))
        torque = float(payload.get("torque_nm", 40.0))
        wear = float(payload.get("tool_wear_min", 100.0))
        ptype = int(payload.get("product_type_code", 1))
        fmap = {
            "air_temperature_k": air_k,
            "process_temperature_k": proc_k,
            "rotational_speed_rpm": rpm,
            "torque_nm": torque,
            "tool_wear_min": wear,
            "product_type_code": ptype,
            "temp_diff_k": proc_k - air_k,
            "power_w": torque * rpm * (2.0 * np.pi / 60.0),
            "overstrain_index": torque * wear,
            "torque_speed_ratio": torque / max(1.0, rpm),
            "heat_dissipation_risk": (proc_k - air_k) * (1400.0 / max(1.0, rpm)),
            "wear_power_interaction": wear * (torque * rpm * (2.0 * np.pi / 60.0)) / 1000.0,
        }
        x_arr = np.array([[fmap[f] for f in feats]], dtype=np.float32)
        prob = float(art["model"].predict_proba(x_arr)[0, 1])
        shap_factors = compute_shap_contributions(art["model"], feats, x_arr[0], top_k=5)
        health = round(max(5.0, 100.0 * (1.0 - prob)), 2)
        risk = score_operational_risk(ml_failure_probability=prob, machine_health_index=health)
        root_cause = analyze_root_causes(entity_id, {"process_temperature_k": proc_k}, shap_factors)
        impact = compute_impact(disruption_probability=prob, estimated_downtime_hours=float(payload.get("estimated_downtime_hours", 3.5)))
        recs = get_actions(entity_id, risk["risk_level"], root_cause["probable_contributing_factors"])
        return {
            "entity_id": entity_id,
            "mode": mode,
            "model_used": art["algorithm"],
            "machine_health_index": health,
            "risk_profile": risk,
            "root_cause_analysis": root_cause,
            "business_impact": impact,
            "recommendations": recs,
        }

    # production_line mode (uses production_disruption & quality_deviation models)
    dis_art = ds.models["production_disruption"]
    qual_art = ds.models["quality_deviation"]

    wf_ratio = float(payload.get("workforce_availability_ratio", 0.94))
    mat_ratio = float(payload.get("material_availability_ratio", 0.98))
    oee = float(payload.get("oee_overall", 0.74))
    cond = float(payload.get("equipment_condition_score", 7.2))
    absent_pct = float(payload.get("absenteeism_rate_pct", max(0.0, (1.0 - wf_ratio) * 100.0)))
    demand_ratio = float(payload.get("demand_pressure_ratio", 1.0))
    defect_ppm = float(payload.get("defect_rate_ppm", 3200.0))

    line_row = ds.mfg_ops[ds.mfg_ops["line_id"] == entity_id].tail(1)
    if line_row.empty:
        line_row = ds.mfg_ops.tail(1)
    base_dict = line_row.iloc[0].to_dict()
    base_dict.update(
        {
            "equipment_condition_score": cond,
            "staffing_ratio": wf_ratio,
            "absenteeism_rate_pct": absent_pct,
            "demand_load_ratio": demand_ratio,
            "oee_overall_lag1": oee,
            "defect_rate_ppm_lag1": defect_ppm,
            "downtime_category_material_lag1": max(0.0, (1.0 - mat_ratio) * 45.0),
        }
    )
    x_dis = np.array([[float(base_dict.get(f, 0.0)) for f in dis_art["features"]]], dtype=np.float32)
    dis_prob = float(dis_art["model"].predict_proba(x_dis)[0, 1])

    x_qual = np.array([[float(base_dict.get(f, 0.0)) for f in qual_art["features"]]], dtype=np.float32)
    qual_prob = float(qual_art["model"].predict_proba(x_qual)[0, 1])

    shap_factors = compute_shap_contributions(dis_art["model"], dis_art["features"], x_dis[0], top_k=5)
    risk = score_operational_risk(
        ml_disruption_probability=dis_prob,
        machine_health_index=cond * 10.0,
        oee_overall=oee,
        defect_rate_ppm=defect_ppm,
        material_availability_ratio=mat_ratio,
        workforce_availability_ratio=wf_ratio,
        delivery_urgency_score=min(1.0, max(0.1, (demand_ratio - 0.8) / 0.7)),
    )
    ops_context = {
        "material_availability_ratio": mat_ratio,
        "workforce_availability_ratio": wf_ratio,
        "defect_rate_ppm": defect_ppm,
        "oee_overall": oee,
        "demand_pressure_ratio": demand_ratio,
        "process_temperature_k": payload.get("process_temperature_k"),
        "vibration": payload.get("vibration"),
    }
    root_cause = analyze_root_causes(entity_id, ops_context, shap_factors)
    dt_hours = float(payload.get("estimated_downtime_hours", max(0.5, dis_prob * 6.5)))
    impact = compute_impact(
        disruption_probability=dis_prob,
        estimated_downtime_hours=dt_hours,
        defect_rate=defect_ppm / 1_000_000.0,
        material_shortage_units=int(max(0.0, (1.0 - mat_ratio) * 450.0)),
        workforce_deficit_workers=int(max(0.0, (1.0 - wf_ratio) * 12.0)),
    )
    recs = get_actions(entity_id, risk["risk_level"], root_cause["probable_contributing_factors"])
    return {
        "entity_id": entity_id,
        "mode": mode,
        "model_used": f"{dis_art['algorithm']} + {qual_art['algorithm']}",
        "quality_deviation_probability": round(qual_prob, 4),
        "risk_profile": risk,
        "root_cause_analysis": root_cause,
        "business_impact": impact,
        "recommendations": recs,
    }
