"""Workforce & Shift Constraints endpoints."""

from __future__ import annotations

from fastapi import APIRouter, Query

from backend.services.data_loader import get_datastore

router = APIRouter(prefix="/api/workforce", tags=["Workforce"])


@router.get("")
def get_workforce(shortage_only: bool = Query(False)):
    ds = get_datastore()
    df = ds.workforce.copy()
    if shortage_only:
        df = df[df["workforce_shortage_flag"] == 1]

    df = df.sort_values(["workforce_shortage_flag", "absenteeism_count"], ascending=False)
    planned_total = int(ds.workforce["planned_workforce"].sum())
    avail_total = int(ds.workforce["available_workforce"].sum())
    absent_total = int(ds.workforce["absenteeism_count"].sum())
    overtime_total = round(float(ds.workforce["overtime_hours"].sum()), 1)
    shortage_shifts = int((ds.workforce["workforce_shortage_flag"] == 1).sum())

    by_line = (
        ds.workforce.groupby(["production_line_id", "plant_id"])
        .agg(
            planned_workforce=("planned_workforce", "sum"),
            available_workforce=("available_workforce", "sum"),
            absenteeism_count=("absenteeism_count", "sum"),
            overtime_hours=("overtime_hours", "sum"),
            shortage_shifts=("workforce_shortage_flag", "sum"),
        )
        .reset_index()
        .sort_values("shortage_shifts", ascending=False)
    )

    return {
        "is_synthetic": True,
        "summary": {
            "planned_workforce_total": planned_total,
            "available_workforce_total": avail_total,
            "availability_pct": round((avail_total / max(1, planned_total)) * 100.0, 1),
            "total_absenteeism": absent_total,
            "total_overtime_hours": overtime_total,
            "constrained_shifts": shortage_shifts,
        },
        "line_summary": by_line.to_dict(orient="records"),
        "schedules": df.head(100).to_dict(orient="records"),
    }
