"""AI Recommendations endpoint."""

from __future__ import annotations

import json
from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from backend.database import AlertRecord, get_db
from backend.services.alert_initializer import seed_initial_alerts_if_empty
from backend.services.recommendation_service import get_actions

router = APIRouter(prefix="/api/recommendations", tags=["Recommendations"])


@router.get("")
def list_recommendations(db: Session = Depends(get_db)):
    seed_initial_alerts_if_empty(db)
    alerts = (
        db.query(AlertRecord)
        .filter(AlertRecord.status != "RESOLVED")
        .order_by(AlertRecord.operational_risk_score.desc())
        .all()
    )
    recs_out = []
    seen_ids = set()
    for a in alerts:
        factors = json.loads(a.contributing_factors_json or "[]")
        actions = get_actions(a.entity_id, a.severity, factors)
        for act in actions:
            if act["action_id"] in seen_ids:
                continue
            seen_ids.add(act["action_id"])
            act_copy = dict(act)
            act_copy.update(
                {
                    "entity_id": a.entity_id,
                    "disruption_type": a.disruption_type,
                    "risk_score": round(float(a.operational_risk_score), 1),
                    "estimated_financial_impact_usd": round(float(a.estimated_financial_impact_usd), 2),
                }
            )
            recs_out.append(act_copy)

    priority_rank = {"CRITICAL": 0, "HIGH": 1, "MEDIUM": 2, "LOW": 3}
    recs_out.sort(key=lambda r: (priority_rank.get(r["priority"], 9), -r["risk_score"]))
    return {"total": len(recs_out), "recommendations": recs_out}
