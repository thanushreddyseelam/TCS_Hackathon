"""AI Recommendations endpoint with SQLite status persistence."""

from __future__ import annotations

import json
from datetime import datetime, timezone
from typing import Literal
from fastapi import APIRouter, Depends
from pydantic import BaseModel
from sqlalchemy.orm import Session

from backend.database import AlertRecord, RecommendationStatusRecord, get_db
from backend.services.alert_initializer import seed_initial_alerts_if_empty
from backend.services.recommendation_service import get_actions

router = APIRouter(prefix="/api/recommendations", tags=["Recommendations"])


class RecommendationStatusUpdate(BaseModel):
    status: Literal["Pending", "In Progress", "Completed"]


@router.get("")
def list_recommendations(db: Session = Depends(get_db)):
    seed_initial_alerts_if_empty(db)
    alerts = (
        db.query(AlertRecord)
        .filter(AlertRecord.status != "RESOLVED")
        .order_by(AlertRecord.operational_risk_score.desc())
        .all()
    )
    status_rows = db.query(RecommendationStatusRecord).all()
    status_map = {r.action_id: r.status for r in status_rows}

    recs_out = []
    seen_ids = set()
    for a in alerts:
        factors = json.loads(a.contributing_factors_json or "[]")
        if not factors and float(a.ml_probability or 0.0) >= 0.40:
            factors = [
                {
                    "category": "ml_failure_signal",
                    "factor": f"ML model predicts {float(a.ml_probability) * 100:.1f}% risk ({a.disruption_type})",
                    "observed_value": round(float(a.ml_probability) * 100.0, 1),
                    "unit": "%",
                    "severity": a.severity,
                }
            ]
        ctx = {
            "peak_risk_score": round(float(a.operational_risk_score), 1),
            "ml_probability": round(float(a.ml_probability), 4),
            "estimated_downtime_hours": round(float(a.estimated_downtime_hours), 2),
        }
        actions = get_actions(a.entity_id, a.severity, factors, context=ctx)
        for act in actions:
            if act["action_id"] in seen_ids:
                continue
            seen_ids.add(act["action_id"])
            act_copy = dict(act)
            act_copy.update(
                {
                    "entity_id": a.entity_id,
                    "disruption_type": a.disruption_type,
                    "reason": a.root_cause_summary,
                    "risk_score": round(float(a.operational_risk_score), 1),
                    "estimated_financial_impact_usd": round(float(a.estimated_financial_impact_usd), 2),
                    "status": status_map.get(act["action_id"], "Pending"),
                }
            )
            recs_out.append(act_copy)

    priority_rank = {"CRITICAL": 0, "HIGH": 1, "MEDIUM": 2, "LOW": 3}
    recs_out.sort(key=lambda r: (priority_rank.get(r["priority"], 9), -r["risk_score"]))
    return {"total": len(recs_out), "recommendations": recs_out}


@router.patch("/{action_id}")
def update_recommendation_status(
    action_id: str,
    body: RecommendationStatusUpdate,
    db: Session = Depends(get_db),
):
    rec = (
        db.query(RecommendationStatusRecord)
        .filter(RecommendationStatusRecord.action_id == action_id)
        .first()
    )
    if rec:
        rec.status = body.status
        rec.updated_at = datetime.now(timezone.utc)
    else:
        rec = RecommendationStatusRecord(action_id=action_id, status=body.status)
        db.add(rec)
    db.commit()
    return {"action_id": action_id, "status": rec.status}
