"""Production Intelligence endpoints (MFG-005 & synthetic production orders)."""

from __future__ import annotations

from fastapi import APIRouter, Query

from backend.routes.dashboard import filter_mfg_scope
from backend.services.data_loader import get_datastore

router = APIRouter(prefix="/api/production", tags=["Production"])


@router.get("/overview")
def get_production_overview(
    plant_id: str | None = Query(None),
    line_id: str | None = Query(None),
    date_range: str | None = Query("12m"),
):
    ds = get_datastore()
    mfg = filter_mfg_scope(ds.mfg_ops, plant_id=plant_id, line_id=line_id, date_range=date_range)
    if mfg.empty:
        mfg = ds.mfg_ops

    planned_total = int(mfg["planned_production_quantity"].sum())
    actual_total = int(mfg["actual_production_quantity"].sum())
    scrap_total = int(mfg["scrap_units"].sum())
    rework_total = int(mfg["rework_units"].sum())
    unplanned_dt_hours = round(float(mfg["downtime_unplanned_minutes"].sum()) / 60.0, 1)
    planned_dt_hours = round(float(mfg["downtime_planned_minutes"].sum()) / 60.0, 1)

    line_perf = (
        mfg.groupby(["line_id", "plant_id", "product_family", "line_type"])
        .agg(
            planned_qty=("planned_production_quantity", "sum"),
            actual_qty=("actual_production_quantity", "sum"),
            oee_mean=("oee_overall", "mean"),
            availability_mean=("oee_availability", "mean"),
            performance_mean=("oee_performance", "mean"),
            quality_mean=("oee_quality", "mean"),
            unplanned_downtime_min=("downtime_unplanned_minutes", "sum"),
            scrap_units=("scrap_units", "sum"),
            rework_units=("rework_units", "sum"),
            defect_rate_ppm=("defect_rate_ppm", "mean"),
            disruption_events=("disruption_target", "sum"),
            last_shift_date=("shift_date", "max"),
        )
        .reset_index()
        .sort_values("oee_mean")
    )

    lines = [
        {
            "line_id": r["line_id"],
            "plant_id": r["plant_id"],
            "product_family": r["product_family"],
            "line_type": r["line_type"],
            "planned_qty": int(r["planned_qty"]),
            "actual_qty": int(r["actual_qty"]),
            "efficiency_pct": round((int(r["actual_qty"]) / max(1, int(r["planned_qty"]))) * 100.0, 1),
            "oee_pct": round(float(r["oee_mean"]) * 100.0, 1),
            "availability_pct": round(float(r["availability_mean"]) * 100.0, 1),
            "performance_pct": round(float(r["performance_mean"]) * 100.0, 1),
            "quality_pct": round(float(r["quality_mean"]) * 100.0, 2),
            "unplanned_downtime_hours": round(float(r["unplanned_downtime_min"]) / 60.0, 1),
            "scrap_units": int(r["scrap_units"]),
            "rework_units": int(r["rework_units"]),
            "defect_rate_ppm": round(float(r["defect_rate_ppm"]), 0),
            "disruption_events": int(r["disruption_events"]),
            "last_shift_date": str(r["last_shift_date"])[:10],
        }
        for _, r in line_perf.iterrows()
    ]

    top_bottlenecks = (
        ds.bottlenecks.sort_values(["count", "avg_utilisation"], ascending=False)
        .head(15)
        .to_dict(orient="records")
    )

    return {
        "summary": {
            "total_planned_units": planned_total,
            "total_actual_units": actual_total,
            "production_efficiency_pct": round((actual_total / max(1, planned_total)) * 100.0, 2),
            "avg_oee_pct": round(float(mfg["oee_overall"].mean()) * 100.0, 2),
            "unplanned_downtime_hours": unplanned_dt_hours,
            "planned_downtime_hours": planned_dt_hours,
            "total_scrap_units": scrap_total,
            "total_rework_units": rework_total,
            "total_copq_usd": round(float(mfg["cost_of_poor_quality_usd"].sum()), 2),
        },
        "lines": lines,
        "bottlenecks": top_bottlenecks,
        "downtime_pareto": ds.downtime_pareto.to_dict(orient="records"),
        "orders_summary": {
            "total_orders": int(len(ds.orders)),
            "at_risk_orders": int((ds.orders["completion_status"] == "AT_RISK").sum()),
            "completed_orders": int((ds.orders["completion_status"] == "COMPLETED").sum()),
            "recent_orders": ds.orders.head(20).to_dict(orient="records"),
        },
    }
