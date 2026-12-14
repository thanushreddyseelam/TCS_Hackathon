"""Executive Overview dashboard endpoints."""

from __future__ import annotations

import pandas as pd
from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from backend.database import AlertRecord, get_db
from backend.services.alert_initializer import seed_initial_alerts_if_empty
from backend.services.data_loader import get_datastore
from backend.services.prediction_service import predict_machine_telemetry_batch
from backend.services.risk_service import score_operational_risk

router = APIRouter(prefix="/api/dashboard", tags=["Dashboard"])


@router.get("/overview")
def get_dashboard_overview(db: Session = Depends(get_db)):
    seed_initial_alerts_if_empty(db)
    ds = get_datastore()

    # Machine health & risk across 100 Microsoft PdM machines
    scored_machines = predict_machine_telemetry_batch(ds.ms_latest_features)
    machines_at_risk = int(((scored_machines["failure_probability"] >= 0.35) | (scored_machines["is_anomaly"])).sum())
    avg_machine_health = float(scored_machines["machine_health_index"].mean())

    # Production efficiency & OEE across 36 lines
    mfg = ds.mfg_ops
    recent_mfg = mfg.sort_values("shift_date").tail(360)  # Last ~10 shifts per line
    avg_oee = float(recent_mfg["oee_overall"].mean())
    total_planned = int(recent_mfg["planned_production_quantity"].sum())
    total_actual = int(recent_mfg["actual_production_quantity"].sum())
    prod_efficiency = round((total_actual / max(1, total_planned)) * 100.0, 2)

    active_alerts = db.query(AlertRecord).filter(AlertRecord.status == "ACTIVE").all()
    critical_alerts = sum(1 for a in active_alerts if a.severity == "CRITICAL")
    high_alerts = sum(1 for a in active_alerts if a.severity == "HIGH")

    mat_short_ratio = float(
        ds.inventory["available_quantity"].sum() / max(1.0, ds.inventory["required_quantity"].sum())
    )
    wf_ratio = float(
        ds.workforce["available_workforce"].sum() / max(1.0, ds.workforce["planned_workforce"].sum())
    )
    plant_risk = score_operational_risk(
        ml_failure_probability=float(scored_machines["failure_probability"].quantile(0.90)),
        ml_disruption_probability=float(recent_mfg["disruption_target"].mean()),
        anomaly_score_norm=float(scored_machines["anomaly_score"].quantile(0.90)),
        machine_health_index=avg_machine_health,
        oee_overall=avg_oee,
        defect_rate_ppm=float(recent_mfg["defect_rate_ppm"].mean()),
        material_availability_ratio=min(1.0, mat_short_ratio),
        workforce_availability_ratio=min(1.0, wf_ratio),
    )

    # Monthly production & disruption trend from MFG-005
    mfg_trend = mfg.copy()
    mfg_trend["month_key"] = pd.to_datetime(mfg_trend["shift_date"]).dt.to_period("M").astype(str)
    trend_df = (
        mfg_trend.groupby("month_key")
        .agg(
            planned_units=("planned_production_quantity", "sum"),
            actual_units=("actual_production_quantity", "sum"),
            avg_oee=("oee_overall", "mean"),
            disruptions=("disruption_target", "sum"),
            downtime_hours=("downtime_unplanned_minutes", lambda s: float(s.sum()) / 60.0),
        )
        .reset_index()
        .tail(12)
    )
    production_trends = [
        {
            "period": r["month_key"],
            "planned_units": int(r["planned_units"]),
            "actual_units": int(r["actual_units"]),
            "oee_pct": round(float(r["avg_oee"]) * 100.0, 1),
            "disruptions": int(r["disruptions"]),
            "downtime_hours": round(float(r["downtime_hours"]), 1),
        }
        for _, r in trend_df.iterrows()
    ]

    # Risk distribution across machines
    probs = scored_machines["failure_probability"]
    risk_distribution = [
        {"level": "LOW (0-29)", "count": int((probs < 0.25).sum())},
        {"level": "MEDIUM (30-59)", "count": int(((probs >= 0.25) & (probs < 0.55)).sum())},
        {"level": "HIGH (60-79)", "count": int(((probs >= 0.55) & (probs < 0.80)).sum())},
        {"level": "CRITICAL (80-100)", "count": int((probs >= 0.80).sum())},
    ]

    # Downtime analysis from pareto
    downtime_analysis = [
        {
            "category": str(r["category"]).replace("_", " ").title(),
            "total_minutes": round(float(r["total_minutes"]), 1),
            "cumulative_pct": round(float(r["cumulative_pct"]), 1),
        }
        for _, r in ds.downtime_pareto.iterrows()
    ]

    return {
        "kpis": {
            "total_production_lines": int(ds.oee_summary["line_id"].nunique()),
            "active_machines": int(len(scored_machines)),
            "machines_at_risk": machines_at_risk,
            "active_disruption_alerts": len(active_alerts),
            "critical_alerts": critical_alerts,
            "high_alerts": high_alerts,
            "production_efficiency_pct": prod_efficiency,
            "average_oee_pct": round(avg_oee * 100.0, 2),
            "average_machine_health": round(avg_machine_health, 1),
            "current_production_status": "ELEVATED_WATCH" if plant_risk["operational_risk_score"] >= 45 else "NOMINAL",
            "overall_plant_risk_score": plant_risk["operational_risk_score"],
            "overall_plant_risk_level": plant_risk["risk_level"],
        },
        "production_trends": production_trends,
        "risk_distribution": risk_distribution,
        "downtime_analysis": downtime_analysis,
        "data_provenance": {
            "machines_source": "Microsoft PdM (real telemetry replay)",
            "production_source": "MFG-005 (synthetic line performance)",
            "inventory_workforce_source": "Synthetic Operational Layer (is_synthetic=True)",
        },
    }
