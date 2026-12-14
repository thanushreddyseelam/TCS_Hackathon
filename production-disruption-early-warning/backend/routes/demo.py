"""API endpoints for testing and displaying production_disruption_demo_dataset pipeline results."""

from __future__ import annotations

from fastapi import APIRouter, HTTPException

from src.data.demo_pipeline import run_demo_pipeline

router = APIRouter(prefix="/api/demo", tags=["Demo Pipeline"])


@router.get("/overview")
def get_demo_pipeline_overview():
    return run_demo_pipeline()


@router.get("/scenario/{asset_id}")
def get_demo_asset_scenario(asset_id: str):
    data = run_demo_pipeline()
    scenarios = data.get("early_warning_scenarios", {})
    key = asset_id.upper()
    if key not in scenarios:
        raise HTTPException(
            status_code=404,
            detail=f"Early warning walkthrough available for DEMO-M03 and DEMO-M06; got '{asset_id}'.",
        )
    return {
        "provenance_disclaimer": data["provenance_disclaimer"],
        "asset_id": key,
        "scenario": scenarios[key],
    }
