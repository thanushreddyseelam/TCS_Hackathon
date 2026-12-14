"""FastAPI endpoints for uploading and analyzing custom manufacturing CSV datasets."""

from __future__ import annotations

from fastapi import APIRouter, File, Form, HTTPException, UploadFile
from fastapi.responses import PlainTextResponse

from backend.services.custom_dataset_service import (
    delete_uploaded_dataset,
    get_uploaded_dataset_analysis,
    list_uploaded_datasets,
    save_and_analyze_upload,
)

router = APIRouter(prefix="/api/datasets", tags=["Custom Datasets"])

SAMPLE_CSV_TEMPLATE = """machine_id,datetime,volt,rotate,pressure,vibration,material_available_pct,available_workforce,planned_workforce,downtime_minutes
CUSTOM-M01,2026-12-10T06:00:00,171.4,448.0,101.2,38.5,98,12,12,0
CUSTOM-M02,2026-12-10T08:00:00,198.2,412.5,119.8,63.4,52,7,12,55
CUSTOM-M03,2026-12-10T10:00:00,168.9,452.1,99.4,41.2,94,11,12,10
CUSTOM-M04,2026-12-10T12:00:00,204.5,398.0,126.1,71.8,44,6,12,75
"""


@router.get("")
def get_datasets():
    return {"datasets": list_uploaded_datasets()}


@router.get("/sample-template")
def download_sample_template():
    return PlainTextResponse(
        content=SAMPLE_CSV_TEMPLATE,
        media_type="text/csv",
        headers={"Content-Disposition": "attachment; filename=sample_manufacturing_telemetry.csv"},
    )


@router.post("/upload")
async def upload_dataset(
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
        return analysis
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except Exception as exc:
        raise HTTPException(status_code=422, detail=f"Failed to parse or analyze CSV: {exc}") from exc


@router.get("/{dataset_id}")
def get_dataset_detail(dataset_id: str):
    data = get_uploaded_dataset_analysis(dataset_id)
    if not data:
        raise HTTPException(status_code=404, detail=f"Uploaded dataset '{dataset_id}' not found")
    return data


@router.delete("/{dataset_id}")
def remove_dataset(dataset_id: str):
    ok = delete_uploaded_dataset(dataset_id)
    if not ok:
        raise HTTPException(status_code=404, detail=f"Uploaded dataset '{dataset_id}' not found")
    return {"deleted": True, "dataset_id": dataset_id}
