"""Phase 6D: Deterministic Operational & Safety Recommendation Engine (clear, actionable guidance)."""

from __future__ import annotations

from typing import Any


def generate_recommendations(
    entity_id: str,
    risk_level: str,
    probable_factors: list[dict[str, Any]],
) -> list[dict[str, Any]]:
    """Generate prioritized preventive actions based on verified rules and risk drivers."""
    recs: list[dict[str, Any]] = []
    categories = {f.get("category") for f in probable_factors}

    if categories & {"machine_thermal", "machine_vibration", "machine_electrical", "maintenance_overdue"}:
        recs.append(
            {
                "action_id": f"REC-{entity_id}-MNT",
                "category": "Machine & Maintenance",
                "priority": "CRITICAL" if risk_level == "CRITICAL" else "HIGH",
                "title": "Do preventive machine check (temperature & vibration)",
                "description": (
                    f"Send maintenance technician to inspect {entity_id} bearings, cooling loop, "
                    "and alignment before the next shift starts."
                ),
                "responsible_team": "Maintenance Team",
                "expected_benefit": "Cuts sudden breakdown risk by 40-65% and avoids costly repairs.",
                "recommended_deadline": "Within 2 hours" if risk_level == "CRITICAL" else "Within 8 hours",
            }
        )

    if "material_shortage" in categories:
        recs.append(
            {
                "action_id": f"REC-{entity_id}-MAT",
                "category": "Material & Stock",
                "priority": "HIGH",
                "title": "Arrange urgent raw material stock & call supplier",
                "description": (
                    "Check reserve stock on nearby lines, follow up with backup supplier for fast delivery, "
                    "and hold low-priority orders if stock is tight."
                ),
                "responsible_team": "Stores & Purchase Team",
                "expected_benefit": "Stops line stoppage due to zero stock and protects customer delivery.",
                "recommended_deadline": "Within 4 hours",
            }
        )

    if "workforce_shortage" in categories:
        recs.append(
            {
                "action_id": f"REC-{entity_id}-WKF",
                "category": "Staff & Shift",
                "priority": "HIGH" if risk_level in {"CRITICAL", "HIGH"} else "MEDIUM",
                "title": "Shift multi-skilled operators & approve overtime",
                "description": (
                    "Move available trained workers from slow lines or approve 2 hours overtime "
                    "so key stations have enough staff."
                ),
                "responsible_team": "Shift Supervisor & HR",
                "expected_benefit": "Keeps bottleneck stations running smoothly without output drop.",
                "recommended_deadline": "Before next shift",
            }
        )

    if "quality_deviation" in categories:
        recs.append(
            {
                "action_id": f"REC-{entity_id}-QUA",
                "category": "Quality Check",
                "priority": "HIGH",
                "title": "Check current batch quality & machine calibration",
                "description": (
                    "Hold the suspect batch for sample checking, inspect tool wear, "
                    "and reset machine calibration before full speed."
                ),
                "responsible_team": "Quality Control (QC) Team",
                "expected_benefit": "Stops scrap/rework waste and prevents defective dispatch.",
                "recommended_deadline": "Within 1 hour",
            }
        )

    if "demand_surge" in categories or "production_efficiency" in categories:
        recs.append(
            {
                "action_id": f"REC-{entity_id}-DEM",
                "category": "Production Planning",
                "priority": "MEDIUM",
                "title": "Re-balance line load & focus on urgent orders",
                "description": (
                    "Move non-urgent stock orders to free lines and clear high-priority customer orders first."
                ),
                "responsible_team": "Production Planning Team",
                "expected_benefit": "Protects on-time delivery and reduces line bottleneck jam.",
                "recommended_deadline": "Within 12 hours",
            }
        )

    if not recs:
        recs.append(
            {
                "action_id": f"REC-{entity_id}-MON",
                "category": "Routine Check",
                "priority": "LOW",
                "title": "Continue normal monitoring & scheduled checks",
                "description": f"No urgent problem found for {entity_id}; follow regular maintenance timetable.",
                "responsible_team": "Control Room Team",
                "expected_benefit": "Keeps steady output without extra downtime.",
                "recommended_deadline": "Next shift review",
            }
        )

    return recs
