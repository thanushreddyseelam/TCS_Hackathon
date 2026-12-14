"""FastAPI routes for chronological Anomaly Detection, Trigger Timing, and Root Cause Reports."""

from __future__ import annotations

from fastapi import APIRouter, File, Form, HTTPException, Query, UploadFile
from fastapi.responses import PlainTextResponse

from backend.services.custom_dataset_service import (
    get_anomaly_report,
    list_uploaded_datasets,
    save_and_analyze_upload,
)

router = APIRouter(prefix="/api/anomalies", tags=["Anomaly Detection & XAI"])

SAMPLE_ABNORMAL_TIMELINE_CSV = """machine_id,production_line,datetime,temperature,vibration,pressure,volt,downtime_minutes,planned_quantity,actual_quantity,defect_count,material_available_pct
MCH-001,LINE-A,2026-11-14 08:00:00,72.0,1.6,100.5,171.2,0,120,120,0,98
MCH-001,LINE-A,2026-11-14 09:00:00,73.1,1.7,101.0,170.8,0,120,119,1,97
MCH-001,LINE-A,2026-11-14 10:00:00,72.8,1.6,100.2,171.5,0,120,120,0,97
MCH-001,LINE-A,2026-11-14 11:00:00,73.5,1.8,100.8,170.4,0,120,118,1,96
MCH-001,LINE-A,2026-11-14 12:00:00,73.0,1.7,100.6,171.0,0,120,120,0,96
MCH-002,LINE-A,2026-11-14 08:00:00,72.0,1.6,100.2,171.0,0,120,119,1,96
MCH-002,LINE-A,2026-11-14 09:00:00,76.0,2.1,102.4,172.3,0,120,118,1,95
MCH-002,LINE-A,2026-11-14 10:00:00,84.0,3.8,108.5,176.0,18,120,101,4,94
MCH-002,LINE-A,2026-11-14 11:00:00,91.0,5.2,115.2,188.4,42,120,82,9,93
MCH-002,LINE-A,2026-11-14 12:00:00,95.0,6.2,122.4,199.5,65,120,64,14,92
MCH-003,LINE-B,2026-11-14 08:00:00,71.5,1.5,99.8,170.1,0,100,100,0,95
MCH-003,LINE-B,2026-11-14 09:00:00,72.2,1.6,100.1,170.6,0,100,99,0,88
MCH-003,LINE-B,2026-11-14 10:00:00,72.4,1.6,100.0,169.9,10,100,95,1,68
MCH-003,LINE-B,2026-11-14 11:00:00,72.0,1.5,99.7,170.2,35,100,62,1,52
MCH-003,LINE-B,2026-11-14 12:00:00,72.1,1.6,99.9,170.4,45,100,54,1,46
"""

SAMPLE_HEALTHY_TIMELINE_CSV = """machine_id,production_line,datetime,temperature,vibration,pressure,volt,downtime_minutes,planned_quantity,actual_quantity,defect_count,material_available_pct
MCH-101,LINE-H1,2026-11-14 08:00:00,71.2,1.55,100.1,170.4,0,120,120,0,98
MCH-101,LINE-H1,2026-11-14 09:00:00,72.0,1.62,100.6,171.0,0,120,119,1,98
MCH-101,LINE-H1,2026-11-14 10:00:00,72.4,1.58,100.2,170.8,0,120,120,0,97
MCH-101,LINE-H1,2026-11-14 11:00:00,71.8,1.60,99.9,170.5,0,120,118,1,97
MCH-101,LINE-H1,2026-11-14 12:00:00,72.1,1.57,100.3,171.1,0,120,120,0,96
MCH-102,LINE-H2,2026-11-14 08:00:00,73.0,1.68,101.0,171.2,0,110,110,0,96
MCH-102,LINE-H2,2026-11-14 09:00:00,73.4,1.72,101.3,170.9,0,110,109,1,96
MCH-102,LINE-H2,2026-11-14 10:00:00,72.9,1.65,100.8,171.4,0,110,110,0,95
MCH-102,LINE-H2,2026-11-14 11:00:00,73.2,1.69,101.1,170.7,0,110,109,0,95
MCH-102,LINE-H2,2026-11-14 12:00:00,73.1,1.67,100.9,171.0,0,110,110,0,95
"""


def _build_sources_list() -> list[dict[str, str]]:
    sources = [
        {"dataset_id": "builtin_demo_dataset", "label": "Demo Dataset (DEMO-M01..M06)"},
        {"dataset_id": "builtin_plant_telemetry", "label": "Plant Telemetry (Latest 24h Window)"},
    ]
    for up in list_uploaded_datasets():
        sources.insert(
            0,
            {
                "dataset_id": up["dataset_id"],
                "label": f"Uploaded: {up['dataset_name']} ({up['row_count']} rows)",
            },
        )
    return sources


@router.get("/overview")
def anomaly_overview(dataset_id: str | None = Query(default=None)):
    report = get_anomaly_report(dataset_id)
    return {
        "available_sources": _build_sources_list(),
        "selected_dataset_id": report["dataset_id"],
        "report": report,
    }


@router.get("/sample-csv")
def get_anomaly_sample_csv(kind: str = Query(default="abnormal")):
    content = SAMPLE_HEALTHY_TIMELINE_CSV if kind.lower() == "healthy" else SAMPLE_ABNORMAL_TIMELINE_CSV
    fname = f"sample_{kind.lower()}_timeline.csv"
    return PlainTextResponse(
        content=content,
        media_type="text/csv",
        headers={"Content-Disposition": f"attachment; filename={fname}"},
    )


@router.post("/analyze")
async def upload_and_analyze_anomalies(
    file: UploadFile = File(...),
    dataset_name: str | None = Form(None),
    is_synthetic: bool = Form(True),
):
    content = await file.read()
    try:
        analysis = save_and_analyze_upload(
            filename=file.filename or "uploaded.csv",
            content=content,
            dataset_name=dataset_name,
            is_synthetic=is_synthetic,
        )
        return {
            "dataset_id": analysis["dataset_id"],
            "dataset_name": analysis["dataset_name"],
            "available_sources": _build_sources_list(),
            "inspection": analysis["inspection"],
            "data_changes_needed": analysis["data_changes_needed"],
            "report": analysis["anomaly_report"],
        }
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except Exception as exc:
        raise HTTPException(status_code=422, detail=f"Failed to analyze anomalies: {exc}") from exc


@router.get("/{dataset_id}")
def get_dataset_anomalies(dataset_id: str):
    report = get_anomaly_report(dataset_id)
    if report["dataset_id"] != dataset_id and dataset_id not in {"builtin_demo_dataset", "builtin_plant_telemetry"}:
        raise HTTPException(status_code=404, detail=f"Anomaly report for '{dataset_id}' not found")
    return report


@router.get("/{dataset_id}/machines/{machine_id}")
def get_machine_anomaly_history(dataset_id: str, machine_id: str):
    report = get_anomaly_report(dataset_id)
    timeline = report.get("machine_timelines", {}).get(machine_id)
    if not timeline:
        raise HTTPException(status_code=404, detail=f"Machine '{machine_id}' not found in '{dataset_id}'")
    events = [e for e in report.get("anomaly_events", []) if e["machine_id"] == machine_id]
    return {
        "dataset_id": report["dataset_id"],
        "dataset_name": report["dataset_name"],
        "detection_timestamp": report["detection_timestamp"],
        "machine_timeline": timeline,
        "events": events,
    }


@router.get("/{dataset_id}/events/{alert_id}")
def get_anomaly_event_report(dataset_id: str, alert_id: str):
    report = get_anomaly_report(dataset_id)
    for ev in report.get("anomaly_events", []):
        if ev["alert_id"] == alert_id:
            return ev
    raise HTTPException(status_code=404, detail=f"Anomaly event '{alert_id}' not found in '{dataset_id}'")
