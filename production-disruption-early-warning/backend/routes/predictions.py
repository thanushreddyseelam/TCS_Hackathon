"""Predictions, Root Cause, Model Evaluation, and Simulation endpoints."""

from __future__ import annotations

import json
import numpy as np
from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from backend.database import PredictionLog, get_db
from backend.schemas.prediction import (
    PredictionAnalyzeRequest,
    ScenarioReplayRequest,
    WhatIfSimulationRequest,
)
from backend.services.data_loader import get_datastore
from backend.services.prediction_service import analyze_single_prediction
from backend.services.risk_service import score_operational_risk
from backend.services.simulation_service import DEMO_SCENARIOS, replay_demo_scenario, run_what_if

router = APIRouter(prefix="/api", tags=["Predictions & Simulation"])


@router.get("/predictions")
def list_predictions():
    ds = get_datastore()
    dis_art = ds.models["production_disruption"]
    qual_art = ds.models["quality_deviation"]

    latest_lines = ds.mfg_ops.sort_values("shift_date").groupby("line_id", sort=False).tail(1).reset_index(drop=True)
    X_dis = latest_lines[dis_art["features"]].to_numpy(dtype=np.float32)
    X_qual = latest_lines[qual_art["features"]].to_numpy(dtype=np.float32)
    dis_probs = dis_art["model"].predict_proba(X_dis)[:, 1]
    qual_probs = qual_art["model"].predict_proba(X_qual)[:, 1]

    inv_by_line = (
        ds.inventory.groupby("production_line_id")
        .agg(avail=("available_quantity", "sum"), req=("required_quantity", "sum"))
        .reset_index()
    )
    inv_map = {
        r["production_line_id"]: float(r["avail"]) / max(1.0, float(r["req"]))
        for _, r in inv_by_line.iterrows()
    }

    items = []
    for idx, row in latest_lines.iterrows():
        line_id = row["line_id"]
        dis_p = float(dis_probs[idx])
        qual_p = float(qual_probs[idx])
        mat_ratio = min(1.2, inv_map.get(line_id, 1.0))
        wf_ratio = float(row["staffing_ratio"])
        risk = score_operational_risk(
            ml_disruption_probability=dis_p,
            machine_health_index=float(row["equipment_condition_score"]) * 10.0,
            oee_overall=float(row["oee_overall"]),
            defect_rate_ppm=float(row["defect_rate_ppm"]),
            material_availability_ratio=mat_ratio,
            workforce_availability_ratio=wf_ratio,
        )
        items.append(
            {
                "line_id": line_id,
                "plant_id": row["plant_id"],
                "product_family": row["product_family"],
                "shift_date": str(row["shift_date"])[:10],
                "disruption_probability": round(dis_p, 4),
                "quality_deviation_probability": round(qual_p, 4),
                "oee_pct": round(float(row["oee_overall"]) * 100.0, 1),
                "material_ratio": round(mat_ratio, 3),
                "workforce_ratio": round(wf_ratio, 3),
                "operational_risk_score": risk["operational_risk_score"],
                "business_impact_score": risk["business_impact_score"],
                "risk_level": risk["risk_level"],
            }
        )

    items.sort(key=lambda x: x["operational_risk_score"], reverse=True)
    return {"total": len(items), "line_predictions": items}


@router.post("/predictions/analyze")
def analyze_prediction(req: PredictionAnalyzeRequest, db: Session = Depends(get_db)):
    payload = req.model_dump()
    res = analyze_single_prediction(payload)
    rp = res["risk_profile"]
    log = PredictionLog(
        entity_id=res["entity_id"],
        prediction_type=res["mode"],
        ml_probability=rp["ml_predicted_probability"],
        operational_risk_score=rp["operational_risk_score"],
        business_impact_score=rp["business_impact_score"],
        risk_level=rp["risk_level"],
        payload_json=json.dumps(payload),
        result_json=json.dumps(res, default=str),
    )
    db.add(log)
    db.commit()
    return res


@router.get("/models/evaluation")
def get_model_evaluation():
    ds = get_datastore()
    comp = ds.model_comparison.copy()
    if "confusion_matrix" in comp.columns:
        comp["confusion_matrix"] = comp["confusion_matrix"].astype(str)
    comp = comp.astype(object).where(comp.notna(), None)
    fi = ds.feature_importance.copy()
    fi = fi.astype(object).where(fi.notna(), None)
    return {
        "model_comparison": comp.to_dict(orient="records"),
        "feature_importance": fi.to_dict(orient="records"),
    }


@router.post("/simulation/what-if")
def simulate_what_if(req: WhatIfSimulationRequest):
    return run_what_if(req.model_dump())


@router.get("/simulation/scenarios")
def list_demo_scenarios():
    return {"scenarios": DEMO_SCENARIOS}


@router.post("/simulation/replay")
def replay_scenario(req: ScenarioReplayRequest):
    return replay_demo_scenario(scenario_id=req.scenario_id, step=req.step)
