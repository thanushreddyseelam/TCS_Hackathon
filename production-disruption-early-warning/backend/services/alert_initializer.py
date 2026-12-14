"""Seed SQLite alerts table on first boot from real ML predictions & operational deficits."""

from __future__ import annotations

import json
import logging

from sqlalchemy.orm import Session

from backend.database import AlertRecord
from backend.services.data_loader import get_datastore
from backend.services.impact_service import compute_impact
from backend.services.prediction_service import predict_machine_telemetry_batch
from backend.services.recommendation_service import get_actions
from backend.services.risk_service import score_operational_risk
from src.intelligence.root_cause import analyze_root_causes

logger = logging.getLogger(__name__)


def seed_initial_alerts_if_empty(db: Session) -> None:
    if db.query(AlertRecord).count() > 0:
        return

    ds = get_datastore()
    scored_machines = predict_machine_telemetry_batch(ds.ms_latest_features)
    top_machines = scored_machines.sort_values(["failure_probability", "anomaly_score"], ascending=False).head(8)

    alerts_to_add: list[AlertRecord] = []

    for idx, row in enumerate(top_machines.itertuples(index=False), start=1):
        prob = float(row.failure_probability)
        anom = float(row.anomaly_score)
        health = float(row.machine_health_index)
        risk = score_operational_risk(ml_failure_probability=prob, anomaly_score_norm=anom, machine_health_index=health)
        rc = analyze_root_causes(
            row.machine_id,
            {
                "vibration": float(row.vibration),
                "volt": float(row.volt),
                "hours_since_last_maint": float(row.hours_since_last_maint),
            },
        )
        dt_hours = round(max(1.0, prob * 8.5), 2)
        impact = compute_impact(disruption_probability=max(0.25, prob), estimated_downtime_hours=dt_hours)
        recs = get_actions(row.machine_id, risk["risk_level"], rc["probable_contributing_factors"])
        top_rec = recs[0]

        alerts_to_add.append(
            AlertRecord(
                alert_code=f"ALT-MCH-{idx:03d}",
                entity_id=row.machine_id,
                entity_type="machine",
                production_line_id=None,
                disruption_type="Machine Failure Risk" if prob >= 0.4 else "Telemetry Anomaly",
                severity=risk["risk_level"] if risk["risk_level"] != "LOW" else "MEDIUM",
                status="ACTIVE",
                ml_probability=prob,
                operational_risk_score=risk["operational_risk_score"],
                business_impact_score=risk["business_impact_score"],
                estimated_downtime_hours=dt_hours,
                estimated_financial_impact_usd=impact["total_estimated_financial_impact_usd"],
                root_cause_summary=rc["summary_explanation"],
                contributing_factors_json=json.dumps(rc["probable_contributing_factors"]),
                recommended_action=top_rec["title"],
                responsible_team=top_rec["responsible_team"],
                is_synthetic=False,
            )
        )

    # Material shortage alerts from synthetic inventory
    shortages = ds.inventory[ds.inventory["material_shortage_flag"] == 1].sort_values("shortage_units", ascending=False).head(5)
    for idx, row in enumerate(shortages.itertuples(index=False), start=1):
        mat_ratio = float(row.available_quantity) / max(1.0, float(row.required_quantity))
        risk = score_operational_risk(
            ml_disruption_probability=round(min(0.92, (1.0 - mat_ratio) * 1.15), 4),
            material_availability_ratio=mat_ratio,
            delivery_urgency_score=min(1.0, float(row.delivery_delay_days) / 7.0),
        )
        rc = analyze_root_causes(
            row.production_line_id,
            {"material_availability_ratio": mat_ratio},
        )
        dt_hours = round(max(1.5, (1.0 - mat_ratio) * 9.0), 2)
        impact = compute_impact(
            disruption_probability=risk["ml_predicted_probability"],
            estimated_downtime_hours=dt_hours,
            material_shortage_units=int(row.shortage_units),
        )
        recs = get_actions(row.production_line_id, risk["risk_level"], rc["probable_contributing_factors"])
        top_rec = recs[0]
        alerts_to_add.append(
            AlertRecord(
                alert_code=f"ALT-MAT-{idx:03d}",
                entity_id=row.material_id,
                entity_type="material",
                production_line_id=row.production_line_id,
                disruption_type="Material Shortage",
                severity=risk["risk_level"] if risk["risk_level"] != "LOW" else "MEDIUM",
                status="ACTIVE",
                ml_probability=risk["ml_predicted_probability"],
                operational_risk_score=risk["operational_risk_score"],
                business_impact_score=risk["business_impact_score"],
                estimated_downtime_hours=dt_hours,
                estimated_financial_impact_usd=impact["total_estimated_financial_impact_usd"],
                root_cause_summary=f"{row.material_name} on {row.production_line_id} is at {mat_ratio*100:.1f}% of required stock (supplier delay {row.delivery_delay_days}d).",
                contributing_factors_json=json.dumps(rc["probable_contributing_factors"]),
                recommended_action=top_rec["title"],
                responsible_team=top_rec["responsible_team"],
                is_synthetic=True,
            )
        )

    # Workforce constraint alerts
    wf_short = ds.workforce[ds.workforce["workforce_shortage_flag"] == 1].head(4)
    for idx, row in enumerate(wf_short.itertuples(index=False), start=1):
        wf_ratio = float(row.available_workforce) / max(1.0, float(row.planned_workforce))
        risk = score_operational_risk(
            ml_disruption_probability=round(min(0.88, (1.0 - wf_ratio) * 1.4), 4),
            workforce_availability_ratio=wf_ratio,
        )
        rc = analyze_root_causes(row.production_line_id, {"workforce_availability_ratio": wf_ratio})
        dt_hours = round(max(1.0, (1.0 - wf_ratio) * 7.0), 2)
        impact = compute_impact(
            disruption_probability=risk["ml_predicted_probability"],
            estimated_downtime_hours=dt_hours,
            workforce_deficit_workers=int(row.absenteeism_count),
        )
        recs = get_actions(row.production_line_id, risk["risk_level"], rc["probable_contributing_factors"])
        top_rec = recs[0]
        alerts_to_add.append(
            AlertRecord(
                alert_code=f"ALT-WKF-{idx:03d}",
                entity_id=row.production_line_id,
                entity_type="workforce",
                production_line_id=row.production_line_id,
                disruption_type="Workforce Shortage",
                severity=risk["risk_level"] if risk["risk_level"] != "LOW" else "MEDIUM",
                status="ACTIVE",
                ml_probability=risk["ml_predicted_probability"],
                operational_risk_score=risk["operational_risk_score"],
                business_impact_score=risk["business_impact_score"],
                estimated_downtime_hours=dt_hours,
                estimated_financial_impact_usd=impact["total_estimated_financial_impact_usd"],
                root_cause_summary=f"Shift {row.shift_id} on {row.production_line_id} has {row.available_workforce}/{row.planned_workforce} operators available.",
                contributing_factors_json=json.dumps(rc["probable_contributing_factors"]),
                recommended_action=top_rec["title"],
                responsible_team=top_rec["responsible_team"],
                is_synthetic=True,
            )
        )

    db.add_all(alerts_to_add)
    db.commit()
    logger.info("Seeded %d real-model & operational alerts into SQLite.", len(alerts_to_add))
