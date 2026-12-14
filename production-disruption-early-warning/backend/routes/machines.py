"""Machine Intelligence endpoints."""

from __future__ import annotations

import pandas as pd
from fastapi import APIRouter, HTTPException, Query

from backend.services.data_loader import get_datastore
from backend.services.impact_service import compute_impact
from backend.services.prediction_service import predict_machine_telemetry_batch
from backend.services.recommendation_service import get_actions
from backend.services.risk_service import score_operational_risk
from src.intelligence.root_cause import analyze_root_causes, compute_shap_contributions

router = APIRouter(prefix="/api/machines", tags=["Machines"])


@router.get("")
def list_machines(
    risk_level: str | None = Query(None),
    model: str | None = Query(None),
    limit: int = Query(100, ge=1, le=200),
):
    ds = get_datastore()
    scored = predict_machine_telemetry_batch(ds.ms_latest_features)

    rows = []
    for r in scored.itertuples(index=False):
        risk = score_operational_risk(
            ml_failure_probability=float(r.failure_probability),
            anomaly_score_norm=float(r.anomaly_score),
            machine_health_index=float(r.machine_health_index),
        )
        item = {
            "machine_id": r.machine_id,
            "source_dataset": "microsoft_pdm",
            "model": str(r.model),
            "age": int(r.age),
            "latest_timestamp": pd.Timestamp(r.datetime).isoformat(),
            "volt": round(float(r.volt), 2),
            "rotate": round(float(r.rotate), 2),
            "pressure": round(float(r.pressure), 2),
            "vibration": round(float(r.vibration), 2),
            "hours_since_last_maint": round(float(r.hours_since_last_maint), 1),
            "error_count_48h": int(r.error_count_48h),
            "failure_probability": float(r.failure_probability),
            "anomaly_score": float(r.anomaly_score),
            "is_anomaly": bool(r.is_anomaly),
            "machine_health_index": float(r.machine_health_index),
            "risk_score": risk["operational_risk_score"],
            "risk_level": risk["risk_level"],
        }
        if risk_level and item["risk_level"] != risk_level.upper():
            continue
        if model and item["model"].lower() != model.lower():
            continue
        rows.append(item)

    rows.sort(key=lambda x: (x["risk_score"], x["failure_probability"]), reverse=True)
    return {"total": len(rows), "machines": rows[:limit]}


@router.get("/{machine_id}")
def get_machine_detail(machine_id: str):
    ds = get_datastore()
    hist = ds.ms_telemetry_recent[ds.ms_telemetry_recent["machine_id"] == machine_id].copy()
    if hist.empty:
        raise HTTPException(status_code=404, detail=f"Machine '{machine_id}' not found")

    scored_hist = predict_machine_telemetry_batch(hist)
    latest = scored_hist.iloc[-1]
    raw_id = int(latest["machineID"])

    risk = score_operational_risk(
        ml_failure_probability=float(latest["failure_probability"]),
        anomaly_score_norm=float(latest["anomaly_score"]),
        machine_health_index=float(latest["machine_health_index"]),
    )

    art = ds.models["machine_failure_microsoft"]
    x_vec = latest[art["features"]].to_numpy(dtype=float)
    shap_factors = compute_shap_contributions(art["model"], art["features"], x_vec, top_k=5)
    rc = analyze_root_causes(
        machine_id,
        {
            "vibration": float(latest["vibration"]),
            "volt": float(latest["volt"]),
            "hours_since_last_maint": float(latest["hours_since_last_maint"]),
        },
        shap_factors,
    )
    dt_hours = round(max(1.0, float(latest["failure_probability"]) * 8.0), 2)
    impact = compute_impact(disruption_probability=float(latest["failure_probability"]), estimated_downtime_hours=dt_hours)
    recs = get_actions(machine_id, risk["risk_level"], rc["probable_contributing_factors"])

    maint_df = ds.ms_maint[ds.ms_maint["machineID"] == raw_id].tail(15)
    err_df = ds.ms_errors[ds.ms_errors["machineID"] == raw_id].tail(15)
    fail_df = ds.ms_failures[ds.ms_failures["machineID"] == raw_id].tail(15)

    recent_telemetry = [
        {
            "timestamp": pd.Timestamp(r.datetime).strftime("%m-%d %H:%M"),
            "volt": round(float(r.volt), 2),
            "rotate": round(float(r.rotate), 2),
            "pressure": round(float(r.pressure), 2),
            "vibration": round(float(r.vibration), 2),
            "failure_probability": float(r.failure_probability),
        }
        for r in scored_hist.tail(48).itertuples(index=False)
    ]

    return {
        "machine_id": machine_id,
        "source_dataset": "microsoft_pdm",
        "model": str(latest["model"]),
        "age": int(latest["age"]),
        "latest_timestamp": pd.Timestamp(latest["datetime"]).isoformat(),
        "volt": round(float(latest["volt"]), 2),
        "rotate": round(float(latest["rotate"]), 2),
        "pressure": round(float(latest["pressure"]), 2),
        "vibration": round(float(latest["vibration"]), 2),
        "hours_since_last_maint": round(float(latest["hours_since_last_maint"]), 1),
        "error_count_48h": int(latest["error_count_48h"]),
        "failure_probability": float(latest["failure_probability"]),
        "anomaly_score": float(latest["anomaly_score"]),
        "is_anomaly": bool(latest["is_anomaly"]),
        "machine_health_index": float(latest["machine_health_index"]),
        "risk_score": risk["operational_risk_score"],
        "risk_level": risk["risk_level"],
        "risk_profile": risk,
        "recent_telemetry": recent_telemetry,
        "maintenance_history": maint_df[["datetime", "comp"]].to_dict(orient="records"),
        "error_history": err_df[["datetime", "errorID"]].to_dict(orient="records"),
        "failure_history": fail_df[["datetime", "failure"]].to_dict(orient="records"),
        "root_cause_analysis": rc,
        "business_impact_estimate": impact,
        "recommendations": recs,
    }
