"""Early Warning Center Alert endpoints."""

from __future__ import annotations

import json
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from backend.database import AlertRecord, get_db
from backend.schemas.alert import AlertStatusUpdate
from backend.services.alert_initializer import seed_initial_alerts_if_empty

router = APIRouter(prefix="/api/alerts", tags=["Alerts"])


def serialize_alert(a: AlertRecord) -> dict:
    return {
        "id": a.id,
        "alert_code": a.alert_code,
        "entity_id": a.entity_id,
        "entity_type": a.entity_type,
        "production_line_id": a.production_line_id,
        "disruption_type": a.disruption_type,
        "severity": a.severity,
        "status": a.status,
        "ml_probability": round(float(a.ml_probability), 4),
        "operational_risk_score": round(float(a.operational_risk_score), 2),
        "business_impact_score": round(float(a.business_impact_score), 2),
        "estimated_downtime_hours": round(float(a.estimated_downtime_hours), 2),
        "estimated_financial_impact_usd": round(float(a.estimated_financial_impact_usd), 2),
        "root_cause_summary": a.root_cause_summary,
        "contributing_factors": json.loads(a.contributing_factors_json or "[]"),
        "recommended_action": a.recommended_action,
        "responsible_team": a.responsible_team,
        "is_synthetic": bool(a.is_synthetic),
        "detected_at": a.detected_at.isoformat() if a.detected_at else "",
    }


@router.get("")
def list_alerts(
    severity: str | None = Query(None),
    status: str | None = Query(None),
    db: Session = Depends(get_db),
):
    seed_initial_alerts_if_empty(db)
    q = db.query(AlertRecord)
    if severity and severity.upper() != "ALL":
        q = q.filter(AlertRecord.severity == severity.upper())
    if status and status.upper() != "ALL":
        q = q.filter(AlertRecord.status == status.upper())
    alerts = q.order_by(AlertRecord.operational_risk_score.desc()).all()
    return {"total": len(alerts), "alerts": [serialize_alert(a) for a in alerts]}


@router.get("/{alert_id}")
def get_alert(alert_id: int, db: Session = Depends(get_db)):
    seed_initial_alerts_if_empty(db)
    alert = db.query(AlertRecord).filter(AlertRecord.id == alert_id).first()
    if not alert:
        raise HTTPException(status_code=404, detail=f"Alert {alert_id} not found")
    return serialize_alert(alert)


@router.patch("/{alert_id}")
def update_alert_status(alert_id: int, body: AlertStatusUpdate, db: Session = Depends(get_db)):
    alert = db.query(AlertRecord).filter(AlertRecord.id == alert_id).first()
    if not alert:
        raise HTTPException(status_code=404, detail=f"Alert {alert_id} not found")
    alert.status = body.status
    db.commit()
    db.refresh(alert)
    return serialize_alert(alert)
