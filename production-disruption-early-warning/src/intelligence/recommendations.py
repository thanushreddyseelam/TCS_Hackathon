"""Phase 6D: Deterministic Operational & Safety Recommendation Engine."""

from __future__ import annotations

from typing import Any


def generate_recommendations(
    entity_id: str,
    risk_level: str,
    probable_factors: list[dict[str, Any]],
) -> list[dict[str, Any]]:
    """Generate prioritized preventive recommendations based on verified rules and risk drivers."""
    recs: list[dict[str, Any]] = []
    categories = {f.get("category") for f in probable_factors}

    if categories & {"machine_thermal", "machine_vibration", "machine_electrical", "maintenance_overdue"}:
        recs.append(
            {
                "action_id": f"REC-{entity_id}-MNT",
                "category": "Machine & Maintenance",
                "priority": "CRITICAL" if risk_level == "CRITICAL" else "HIGH",
                "title": "Schedule immediate preventive inspection & thermal/vibration check",
                "description": (
                    f"Dispatch maintenance technician to inspect {entity_id} bearings, cooling loop, "
                    "and spindle alignment before next shift changeover."
                ),
                "responsible_team": "Reliability & Maintenance Engineering",
                "expected_benefit": "Reduces unplanned breakdown probability by 40-65% and prevents secondary collateral damage.",
                "recommended_deadline": "Within 2 hours" if risk_level == "CRITICAL" else "Within 8 hours",
            }
        )

    if "material_shortage" in categories:
        recs.append(
            {
                "action_id": f"REC-{entity_id}-MAT",
                "category": "Material & Supply Chain",
                "priority": "HIGH",
                "title": "Expedite critical material replenishment & check buffer stock",
                "description": (
                    "Verify safety stock across adjacent lines, expedite open PO with backup supplier, "
                    "and re-sequence non-urgent orders away from constrained SKU."
                ),
                "responsible_team": "Supply Chain & Materials Planning",
                "expected_benefit": "Prevents line starvation downtime and protects on-time OEM order fulfillment.",
                "recommended_deadline": "Within 4 hours",
            }
        )

    if "workforce_shortage" in categories:
        recs.append(
            {
                "action_id": f"REC-{entity_id}-WKF",
                "category": "Workforce & Shift Planning",
                "priority": "HIGH" if risk_level in {"CRITICAL", "HIGH"} else "MEDIUM",
                "title": "Reassign cross-trained operators & approve targeted overtime",
                "description": (
                    "Activate cross-trained floaters from lower-priority cells or approve 2-hour shift overlap "
                    "to restore minimum safe station staffing."
                ),
                "responsible_team": "Plant Operations & Shift Supervisors",
                "expected_benefit": "Restores bottleneck staffing coverage and stabilizes shift throughput.",
                "recommended_deadline": "Before next shift start",
            }
        )

    if "quality_deviation" in categories:
        recs.append(
            {
                "action_id": f"REC-{entity_id}-QUA",
                "category": "Quality Assurance",
                "priority": "HIGH",
                "title": "Hold suspect batch for SPC verification & verify machine calibration",
                "description": (
                    "Perform immediate first-article dimensional check, inspect tool wear, and recalibrate "
                    "process parameters before resuming full-rate production."
                ),
                "responsible_team": "Quality Engineering & Process Control",
                "expected_benefit": "Contains scrap/rework leakage and prevents customer quality escapes.",
                "recommended_deadline": "Immediate (within 1 hour)",
            }
        )

    if "demand_surge" in categories or "production_efficiency" in categories:
        recs.append(
            {
                "action_id": f"REC-{entity_id}-DEM",
                "category": "Production Scheduling",
                "priority": "MEDIUM",
                "title": "Rebalance bottleneck load & prioritize high-SLA production orders",
                "description": (
                    "Shift lower-priority inventory build orders to parallel capacity and protect critical customer deadlines."
                ),
                "responsible_team": "Master Production Scheduling",
                "expected_benefit": "Protects critical SLA commitments and reduces bottleneck queue congestion.",
                "recommended_deadline": "Within 12 hours",
            }
        )

    if not recs:
        recs.append(
            {
                "action_id": f"REC-{entity_id}-MON",
                "category": "Routine Monitoring",
                "priority": "LOW",
                "title": "Continue standard automated telemetry & SPC monitoring",
                "description": f"No immediate intervention required for {entity_id}; maintain scheduled PM cadence.",
                "responsible_team": "Control Room Operations",
                "expected_benefit": "Maintains high OEE baseline with minimal disruption overhead.",
                "recommended_deadline": "Next scheduled review",
            }
        )

    return recs
