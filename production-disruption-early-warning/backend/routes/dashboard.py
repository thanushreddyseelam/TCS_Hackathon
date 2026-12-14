"""Executive Overview and Business Impact endpoints with Plant, Line, and Date Range filtering."""

from __future__ import annotations

import pandas as pd
from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from backend.database import AlertRecord, get_db
from backend.services.alert_initializer import seed_initial_alerts_if_empty
from backend.services.data_loader import get_datastore
from backend.services.prediction_service import predict_machine_telemetry_batch
from backend.services.risk_service import score_operational_risk

router = APIRouter(prefix="/api/dashboard", tags=["Dashboard"])


def filter_mfg_scope(
    mfg_df: pd.DataFrame,
    plant_id: str | None = None,
    line_id: str | None = None,
    date_range: str | None = None,
) -> pd.DataFrame:
    df = mfg_df.copy()
    if plant_id and plant_id != "ALL":
        df = df[df["plant_id"] == plant_id]
    if line_id and line_id != "ALL":
        df = df[df["line_id"] == line_id]
    if df.empty:
        return df

    df["shift_date"] = pd.to_datetime(df["shift_date"])
    if date_range and date_range != "all":
        max_dt = df["shift_date"].max()
        days_map = {"24h": 2, "7d": 14, "30d": 60, "12m": 365}
        days = days_map.get(date_range)
        if days is not None:
            cutoff = max_dt - pd.Timedelta(days=days)
            sliced = df[df["shift_date"] >= cutoff]
            if not sliced.empty:
                df = sliced
    return df


@router.get("/overview")
def get_dashboard_overview(
    plant_id: str | None = Query(None),
    line_id: str | None = Query(None),
    date_range: str | None = Query("12m"),
    db: Session = Depends(get_db),
):
    seed_initial_alerts_if_empty(db)
    ds = get_datastore()

    # Build strict plant -> lines mapping
    full_mfg = ds.mfg_ops
    all_plants = sorted(full_mfg["plant_id"].unique().tolist())
    all_lines = sorted(full_mfg["line_id"].unique().tolist())
    plant_lines_map = {
        p: sorted(full_mfg[full_mfg["plant_id"] == p]["line_id"].unique().tolist())
        for p in all_plants
    }

    # If user passed mismatched plant_id & line_id, respect plant_id and drop invalid line_id
    effective_line = line_id
    if plant_id and plant_id != "ALL" and line_id and line_id != "ALL":
        if line_id not in plant_lines_map.get(plant_id, []):
            effective_line = "ALL"

    mfg = filter_mfg_scope(full_mfg, plant_id=plant_id, line_id=effective_line, date_range=date_range)
    if mfg.empty:
        mfg = full_mfg

    # Machine health & risk across 100 Microsoft PdM machines
    scored_machines = predict_machine_telemetry_batch(ds.ms_latest_features)
    machines_at_risk = int(((scored_machines["failure_probability"] >= 0.35) | (scored_machines["is_anomaly"])).sum())
    avg_machine_health = float(scored_machines["machine_health_index"].mean())

    recent_mfg = mfg.sort_values("shift_date").tail(360)
    avg_oee = float(recent_mfg["oee_overall"].mean())
    total_planned = int(recent_mfg["planned_production_quantity"].sum())
    total_actual = int(recent_mfg["actual_production_quantity"].sum())
    prod_efficiency = round((total_actual / max(1, total_planned)) * 100.0, 2)
    total_downtime_hours = round(
        float(recent_mfg["downtime_unplanned_minutes"].sum() + recent_mfg["downtime_planned_minutes"].sum()) / 60.0,
        1,
    )
    avg_defect_ppm = round(float(recent_mfg["defect_rate_ppm"].mean()), 1)

    active_alerts = db.query(AlertRecord).filter(AlertRecord.status == "ACTIVE").all()
    if effective_line and effective_line != "ALL":
        scoped_alerts = [a for a in active_alerts if a.production_line_id in (None, effective_line)]
    elif plant_id and plant_id != "ALL":
        valid_lines = set(plant_lines_map.get(plant_id, []))
        scoped_alerts = [a for a in active_alerts if a.production_line_id is None or a.production_line_id in valid_lines]
    else:
        scoped_alerts = active_alerts

    critical_alerts = sum(1 for a in scoped_alerts if a.severity == "CRITICAL")
    high_alerts = sum(1 for a in scoped_alerts if a.severity == "HIGH")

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
        defect_rate_ppm=avg_defect_ppm,
        material_availability_ratio=min(1.0, mat_short_ratio),
        workforce_availability_ratio=min(1.0, wf_ratio),
    )

    mfg_trend = mfg.copy()
    mfg_trend["period_key"] = (
        pd.to_datetime(mfg_trend["shift_date"]).dt.strftime("%Y-%m-%d")
        if date_range in {"24h", "7d", "30d"}
        else pd.to_datetime(mfg_trend["shift_date"]).dt.to_period("M").astype(str)
    )
    trend_df = (
        mfg_trend.groupby("period_key")
        .agg(
            planned_units=("planned_production_quantity", "sum"),
            actual_units=("actual_production_quantity", "sum"),
            avg_oee=("oee_overall", "mean"),
            disruptions=("disruption_target", "sum"),
            downtime_hours=("downtime_unplanned_minutes", lambda s: float(s.sum()) / 60.0),
            defect_rate_ppm=("defect_rate_ppm", "mean"),
            first_pass_yield=("first_pass_yield_pct", "mean"),
        )
        .reset_index()
        .tail(12)
    )
    production_trends = [
        {
            "period": r["period_key"],
            "planned_units": int(r["planned_units"]),
            "actual_units": int(r["actual_units"]),
            "oee_pct": round(float(r["avg_oee"]) * 100.0, 1),
            "disruptions": int(r["disruptions"]),
            "downtime_hours": round(float(r["downtime_hours"]), 1),
            "defect_rate_ppm": round(float(r["defect_rate_ppm"]), 0),
            "first_pass_yield_pct": round(float(r["first_pass_yield"]), 2),
        }
        for _, r in trend_df.iterrows()
    ]

    health_by_model = (
        scored_machines.groupby("model")
        .agg(
            avg_health=("machine_health_index", "mean"),
            avg_failure_prob=("failure_probability", "mean"),
            machine_count=("machine_id", "count"),
        )
        .reset_index()
    )
    machine_health_trends = [
        {
            "model": str(r["model"]),
            "avg_health": round(float(r["avg_health"]), 1),
            "avg_failure_prob_pct": round(float(r["avg_failure_prob"]) * 100.0, 1),
            "machine_count": int(r["machine_count"]),
        }
        for _, r in health_by_model.iterrows()
    ]

    dt_by_line = (
        mfg.groupby("line_id")
        .agg(
            unplanned_hours=("downtime_unplanned_minutes", lambda s: round(float(s.sum()) / 60.0, 1)),
            planned_hours=("downtime_planned_minutes", lambda s: round(float(s.sum()) / 60.0, 1)),
        )
        .reset_index()
        .sort_values("unplanned_hours", ascending=False)
        .head(8)
    )
    downtime_by_line = dt_by_line.to_dict(orient="records")

    probs = scored_machines["failure_probability"]
    risk_distribution = [
        {"level": "LOW (0-29)", "count": int((probs < 0.25).sum())},
        {"level": "MEDIUM (30-59)", "count": int(((probs >= 0.25) & (probs < 0.55)).sum())},
        {"level": "HIGH (60-79)", "count": int(((probs >= 0.55) & (probs < 0.80)).sum())},
        {"level": "CRITICAL (80-100)", "count": int((probs >= 0.80).sum())},
    ]

    downtime_analysis = [
        {
            "category": str(r["category"]).replace("_", " ").title(),
            "total_minutes": round(float(r["total_minutes"]), 1),
            "cumulative_pct": round(float(r["cumulative_pct"]), 1),
        }
        for _, r in ds.downtime_pareto.iterrows()
    ]

    return {
        "filters": {
            "plants": all_plants,
            "lines": all_lines,
            "plant_lines_map": plant_lines_map,
            "applied": {
                "plant_id": plant_id or "ALL",
                "line_id": effective_line or "ALL",
                "date_range": date_range or "12m",
            },
        },
        "kpis": {
            "total_production_lines": int(mfg["line_id"].nunique()),
            "active_machines": int(len(scored_machines)),
            "machines_at_risk": machines_at_risk,
            "predicted_disruptions": int(recent_mfg["disruption_target"].sum()),
            "active_disruption_alerts": len(scoped_alerts),
            "critical_alerts": critical_alerts,
            "high_alerts": high_alerts,
            "production_efficiency_pct": prod_efficiency,
            "average_oee_pct": round(avg_oee * 100.0, 2),
            "average_machine_health": round(avg_machine_health, 1),
            "total_downtime_hours": total_downtime_hours,
            "defect_rate_ppm": avg_defect_ppm,
            "current_production_status": "ELEVATED_WATCH" if plant_risk["operational_risk_score"] >= 45 else "NOMINAL",
            "overall_plant_risk_score": plant_risk["operational_risk_score"],
            "overall_plant_risk_level": plant_risk["risk_level"],
        },
        "production_trends": production_trends,
        "machine_health_trends": machine_health_trends,
        "downtime_by_line": downtime_by_line,
        "risk_distribution": risk_distribution,
        "downtime_analysis": downtime_analysis,
        "data_provenance": {
            "machines_source": "Microsoft PdM (telemetry replay)",
            "production_source": "MFG-005 (synthetic line performance)",
            "inventory_workforce_source": "Synthetic Operational Layer (is_synthetic=True)",
        },
    }


@router.get("/business-impact")
def get_business_impact_overview(
    plant_id: str | None = Query(None),
    line_id: str | None = Query(None),
    date_range: str | None = Query("12m"),
    db: Session = Depends(get_db),
):
    seed_initial_alerts_if_empty(db)
    ds = get_datastore()
    mfg = filter_mfg_scope(ds.mfg_ops, plant_id=plant_id, line_id=line_id, date_range=date_range)
    if mfg.empty:
        mfg = ds.mfg_ops

    alerts = db.query(AlertRecord).filter(AlertRecord.status != "RESOLVED").all()
    if line_id and line_id != "ALL":
        alerts = [a for a in alerts if a.production_line_id in (None, line_id)]
    elif plant_id and plant_id != "ALL":
        valid_lines = set(ds.mfg_ops[ds.mfg_ops["plant_id"] == plant_id]["line_id"].unique())
        alerts = [a for a in alerts if a.production_line_id is None or a.production_line_id in valid_lines]

    total_alert_impact_usd = round(sum(float(a.estimated_financial_impact_usd) for a in alerts), 2)
    total_alert_dt_hours = round(sum(float(a.estimated_downtime_hours) for a in alerts), 1)

    orders = ds.orders
    if plant_id and plant_id != "ALL":
        orders = orders[orders["plant_id"] == plant_id]
    if line_id and line_id != "ALL":
        orders = orders[orders["production_line_id"] == line_id]
    at_risk_orders = orders[orders["completion_status"] == "AT_RISK"]
    delayed_orders_value = round(
        float(((at_risk_orders["planned_quantity"] - at_risk_orders["actual_quantity"]).clip(lower=0) * at_risk_orders["unit_revenue_usd"]).sum()),
        2,
    )

    recent_mfg = mfg.sort_values("shift_date").tail(360)
    potential_prod_loss_units = int((recent_mfg["planned_production_quantity"] - recent_mfg["actual_production_quantity"]).clip(lower=0).sum())
    total_copq_usd = round(float(recent_mfg["cost_of_poor_quality_usd"].sum()), 2)
    total_downtime_cost_usd = round(float(recent_mfg["total_downtime_cost_usd"].sum()), 2)
    total_scrap_cost_usd = round(float(recent_mfg["scrap_cost_usd"].sum()), 2)
    total_rework_cost_usd = round(float(recent_mfg["rework_cost_usd"].sum()), 2)

    by_line = (
        recent_mfg.groupby(["line_id", "plant_id", "product_family"])
        .agg(
            lost_units=("planned_production_quantity", lambda s: int((s - recent_mfg.loc[s.index, "actual_production_quantity"]).clip(lower=0).sum())),
            downtime_hours=("downtime_unplanned_minutes", lambda s: round(float(s.sum()) / 60.0, 1)),
            downtime_cost_usd=("total_downtime_cost_usd", lambda s: round(float(s.sum()), 2)),
            copq_usd=("cost_of_poor_quality_usd", lambda s: round(float(s.sum()), 2)),
        )
        .reset_index()
        .sort_values("downtime_cost_usd", ascending=False)
        .head(12)
    )

    return {
        "is_estimate": True,
        "assumptions": {
            "source_scope": f"Plant={plant_id or 'ALL'}, Line={line_id or 'ALL'}, Window={date_range or '12m'}",
            "note": "Financial figures combine MFG-005 shift cost fields with transparent Business Impact Engine estimates.",
        },
        "summary": {
            "potential_production_loss_units": potential_prod_loss_units,
            "estimated_alert_downtime_hours": total_alert_dt_hours,
            "active_alert_revenue_at_risk_usd": total_alert_impact_usd,
            "delayed_orders_count": int(len(at_risk_orders)),
            "delayed_orders_revenue_at_risk_usd": delayed_orders_value,
            "quality_losses_copq_usd": total_copq_usd,
            "downtime_cost_usd": total_downtime_cost_usd,
            "scrap_cost_usd": total_scrap_cost_usd,
            "rework_cost_usd": total_rework_cost_usd,
            "affected_lines_count": int(len(by_line)),
        },
        "impact_breakdown": [
            {"category": "Downtime Overhead & Loss", "amount_usd": total_downtime_cost_usd},
            {"category": "Quality & COPQ Loss", "amount_usd": total_copq_usd},
            {"category": "Active Alert Risk Exposure", "amount_usd": total_alert_impact_usd},
            {"category": "Delayed Order Exposure", "amount_usd": delayed_orders_value},
        ],
        "affected_lines": by_line.to_dict(orient="records"),
        "delayed_orders": at_risk_orders.head(15).to_dict(orient="records"),
    }
