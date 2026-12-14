"""Phase 6D: Dynamic, Data-Driven Operational & Safety Recommendation Engine."""

from __future__ import annotations

import re
from typing import Any


def _extract_number(text: str) -> str | None:
    m = re.search(r"(-?\d[\d,]*(?:\.\d+)?)\s*(?:K|RMS|V|Nm|min|hrs|hours|%|PPM)?", text)
    return m.group(0).strip() if m else None


def _target_label(entity_id: str, category: str, context: dict[str, Any] | None) -> tuple[str, str]:
    """Return (short_target, scope_note) referencing affected assets/rows when provided."""
    if not context:
        return entity_id, ""
    entities_map = context.get("affected_entities_by_cat") or {}
    counts_map = context.get("row_counts_by_cat") or {}
    ents = entities_map.get(category) or []
    cnt = counts_map.get(category)
    rows_total = context.get("rows_analyzed")

    if ents:
        preview = ", ".join(ents[:3]) + (f" (+{len(ents) - 3} more)" if len(ents) > 3 else "")
        count_note = f" across {cnt}/{rows_total} rows" if cnt and rows_total else ""
        return preview, count_note
    if cnt and rows_total:
        return entity_id, f" ({cnt}/{rows_total} rows)"
    return entity_id, ""


def _build_rule_action(
    cat: str,
    factor: dict[str, Any],
    entity_id: str,
    risk_level: str,
    context: dict[str, Any] | None,
) -> dict[str, Any] | None:
    f_text = factor.get("factor", "")
    f_sev = factor.get("severity") or risk_level
    obs = factor.get("observed_value")
    unit = factor.get("unit", "")
    metric_str = f"{obs}{(' ' + unit) if unit else ''}".strip() if obs is not None else (_extract_number(f_text) or "")
    targets, scope_note = _target_label(entity_id, cat, context)
    is_urgent = risk_level == "CRITICAL" or f_sev == "CRITICAL"

    templates: dict[str, dict[str, Any]] = {
        "machine_thermal": {
            "suffix": "THM",
            "category": "Cooling & Temperature",
            "priority": "CRITICAL" if is_urgent else "HIGH",
            "title": f"Cool down {targets}" + (f" (heat at {metric_str})" if metric_str else " (high process heat)"),
            "description": (
                f"Process temperature reached {metric_str or 'above limit'} on {targets}{scope_note}. "
                "Clean cooling fans, flush coolant line, and inspect thermal sensor calibration."
            ),
            "team": "Maintenance Team",
            "benefit": "Brings process heat back under 312.5 K and stops thermal shutdowns.",
            "deadline": "Within 2 hours" if is_urgent else "Within 6 hours",
        },
        "machine_vibration": {
            "suffix": "VIB",
            "category": "Vibration & Alignment",
            "priority": "CRITICAL" if is_urgent else "HIGH",
            "title": f"Fix heavy vibration on {targets}" + (f" ({metric_str})" if metric_str else ""),
            "description": (
                f"Vibration hit {metric_str or 'above 48 RMS'} on {targets}{scope_note}. "
                "Tighten base bolts, balance rotating shaft, and check bearing grease/wear."
            ),
            "team": "Maintenance Team",
            "benefit": "Cuts bearing seizure and sudden breakdown chance by 40-65%.",
            "deadline": "Within 2 hours" if is_urgent else "Within 8 hours",
        },
        "machine_electrical": {
            "suffix": "ELC",
            "category": "Power & Voltage",
            "priority": "HIGH" if is_urgent else "MEDIUM",
            "title": f"Stabilise voltage on {targets}" + (f" ({metric_str})" if metric_str else ""),
            "description": (
                f"Supply voltage drifted to {metric_str or 'out of 145-195 V band'} on {targets}{scope_note}. "
                "Check AVR/stabiliser output, loose phase terminals, and drive current draw."
            ),
            "team": "Electrical Maintenance",
            "benefit": "Protects drive boards and prevents sudden electrical tripping.",
            "deadline": "Within 4 hours" if is_urgent else "Within 12 hours",
        },
        "maintenance_overdue": {
            "suffix": "MNT",
            "category": "Scheduled Service",
            "priority": "HIGH",
            "title": f"Finish overdue service on {targets}" + (f" ({metric_str})" if metric_str else ""),
            "description": (
                f"Machine service crossed {metric_str or '450 hrs'} since last check on {targets}{scope_note}. "
                "Complete oil/filter change, belt check, and full lubrication before next shift."
            ),
            "team": "Maintenance Team",
            "benefit": "Restores wear safety margin and cuts unplanned stoppage risk.",
            "deadline": "Before next shift",
        },
        "machine_overstrain": {
            "suffix": "TRQ",
            "category": "Load & Torque",
            "priority": "CRITICAL" if is_urgent else "HIGH",
            "title": f"Reduce high torque load on {targets}" + (f" ({metric_str})" if metric_str else ""),
            "description": (
                f"Torque peaked at {metric_str or 'above 55 Nm'} on {targets}{scope_note}. "
                "Lower feed rate/cut depth by 10-15% and inspect spindle gearbox resistance."
            ),
            "team": "Production & Maintenance",
            "benefit": "Prevents shaft overstrain fault (OSF) and motor overload trip.",
            "deadline": "Within 2 hours",
        },
        "tool_wear": {
            "suffix": "TOL",
            "category": "Tooling Replacement",
            "priority": "CRITICAL" if is_urgent else "HIGH",
            "title": f"Replace worn cutting tool on {targets}" + (f" ({metric_str})" if metric_str else ""),
            "description": (
                f"Tool wear reached {metric_str or 'above 180 min'} on {targets}{scope_note}. "
                "Swap cutting insert immediately during next cycle stop and re-zero offset."
            ),
            "team": "Tool Room & QC",
            "benefit": "Stops tool breakage (TWF) and keeps finished part tolerances intact.",
            "deadline": "Within 1 hour" if is_urgent else "Within 4 hours",
        },
        "machine_pressure": {
            "suffix": "PRS",
            "category": "Hydraulic / Air Pressure",
            "priority": "HIGH" if is_urgent else "MEDIUM",
            "title": f"Check pressure line on {targets}" + (f" ({metric_str})" if metric_str else ""),
            "description": (
                f"Line pressure moved to {metric_str or 'outside 85-118 range'} on {targets}{scope_note}. "
                "Inspect relief valves, hose joints for leaks, and pump regulator setpoint."
            ),
            "team": "Maintenance Team",
            "benefit": "Prevents pressure-related cycle stalls and seal leaks.",
            "deadline": "Within 6 hours",
        },
        "downtime_spike": {
            "suffix": "DWN",
            "category": "Downtime Reduction",
            "priority": "CRITICAL" if is_urgent else "HIGH",
            "title": f"Cut unplanned downtime on {targets}" + (f" ({metric_str})" if metric_str else ""),
            "description": (
                f"Stoppage reached {metric_str or '30+ min'} on {targets}{scope_note}. "
                "Review operator stoppage log, stage fast-changeover kits, and clear top bottleneck."
            ),
            "team": "Line Supervisor",
            "benefit": "Recovers lost shift hours and improves planned-vs-actual output.",
            "deadline": "Today's shift review",
        },
        "material_shortage": {
            "suffix": "MAT",
            "category": "Material & Stock",
            "priority": "CRITICAL" if is_urgent else "HIGH",
            "title": f"Refill low raw material for {targets}" + (f" ({metric_str} left)" if metric_str else ""),
            "description": (
                f"Stock available is only {metric_str or 'below 90%'} on {targets}{scope_note}. "
                "Transfer buffer stock from slow lines, chase supplier dispatch, and hold low-priority batches."
            ),
            "team": "Stores & Purchase Team",
            "benefit": "Prevents dry-run line stoppage and protects customer dispatch dates.",
            "deadline": "Within 3 hours" if is_urgent else "Within 6 hours",
        },
        "workforce_shortage": {
            "suffix": "WKF",
            "category": "Staff & Shift",
            "priority": "HIGH" if risk_level in {"CRITICAL", "HIGH"} else "MEDIUM",
            "title": f"Cover operator gap on {targets}" + (f" ({metric_str} staff)" if metric_str else ""),
            "description": (
                f"Shift staffing is at {metric_str or 'below 85%'} on {targets}{scope_note}. "
                "Move cross-trained workers from standby cells or approve 2 hrs overtime on critical stations."
            ),
            "team": "Shift Supervisor & HR",
            "benefit": "Keeps bottleneck stations manned without dropping shift speed.",
            "deadline": "Before next shift",
        },
        "quality_deviation": {
            "suffix": "QUA",
            "category": "Quality Check",
            "priority": "HIGH" if is_urgent or (obs and float(obs) >= 15000) else "MEDIUM",
            "title": f"Contain defect rise on {targets}" + (f" ({metric_str})" if metric_str else ""),
            "description": (
                f"Defect rate climbed to {metric_str or '10,000+ PPM'} on {targets}{scope_note}. "
                "Quarantine recent batch for 100% check, verify jig/fixture alignment, and check raw batch spec."
            ),
            "team": "Quality Control (QC) Team",
            "benefit": "Stops scrap/rework losses and blocks faulty lot dispatch.",
            "deadline": "Within 1 hour",
        },
        "production_efficiency": {
            "suffix": "OEE",
            "category": "Line Efficiency (OEE)",
            "priority": "HIGH" if obs is not None and float(obs) < 50.0 else "MEDIUM",
            "title": f"Lift low OEE on {targets}" + (f" (at {metric_str})" if metric_str else ""),
            "description": (
                f"OEE dropped to {metric_str or 'below 60%'} on {targets}{scope_note}. "
                "Audit minor micro-stops, verify cycle speed vs takt time, and clear upstream feed jam."
            ),
            "team": "Production Engineering",
            "benefit": "Recovers 8-15% throughput without extra overtime cost.",
            "deadline": "Within 12 hours",
        },
        "demand_surge": {
            "suffix": "DEM",
            "category": "Order & Capacity Plan",
            "priority": "MEDIUM",
            "title": f"Re-balance heavy order load on {targets}" + (f" ({metric_str})" if metric_str else ""),
            "description": (
                f"Order load hit {metric_str or 'above 115% capacity'} on {targets}{scope_note}. "
                "Move non-urgent stock replenishment to spare lines and lock urgent customer slots first."
            ),
            "team": "Production Planning Team",
            "benefit": "Protects urgent delivery SLAs and avoids overtime burnout.",
            "deadline": "Within 12 hours",
        },
        "ml_failure_signal": {
            "suffix": "MLD",
            "category": "Early ML Diagnostic",
            "priority": "CRITICAL" if is_urgent else "HIGH",
            "title": f"Run diagnostic scan on {targets}" + (f" ({metric_str} fail risk)" if metric_str else ""),
            "description": (
                f"Combined sensor pattern triggered {metric_str or 'high'} ML failure risk on {targets}{scope_note}. "
                "Perform 15-min multi-point check (sound, heat, load) even before hard limits breach."
            ),
            "team": "Reliability Engineering",
            "benefit": "Catches multi-sensor degradation early before visible breakdown.",
            "deadline": "Within 4 hours",
        },
    }

    tpl = templates.get(cat)
    if not tpl:
        return None

    return {
        "action_id": f"REC-{entity_id}-{tpl['suffix']}",
        "category": tpl["category"],
        "priority": tpl["priority"],
        "title": tpl["title"],
        "description": tpl["description"],
        "responsible_team": tpl["team"],
        "expected_benefit": tpl["benefit"],
        "recommended_deadline": tpl["deadline"],
    }


def generate_recommendations(
    entity_id: str,
    risk_level: str,
    probable_factors: list[dict[str, Any]],
    context: dict[str, Any] | None = None,
) -> list[dict[str, Any]]:
    """Generate distinct, data-grounded preventive actions tailored to observed factors & metrics."""
    recs: list[dict[str, Any]] = []
    seen_cats: set[str] = set()

    for factor in probable_factors:
        cat = factor.get("category", "")
        if not cat or cat in seen_cats:
            continue
        seen_cats.add(cat)
        built = _build_rule_action(cat, factor, entity_id, risk_level, context)
        if built:
            recs.append(built)

    # Sort highest priority first
    rank = {"CRITICAL": 0, "HIGH": 1, "MEDIUM": 2, "LOW": 3}
    recs.sort(key=lambda r: rank.get(r["priority"], 9))

    if not recs:
        peak = context.get("peak_risk_score") if context else None
        rows = context.get("rows_analyzed") if context else None
        top_ent = context.get("top_entity") if context else None
        dt_avg = context.get("avg_downtime_min") if context else None

        details = []
        if rows:
            details.append(f"{rows} rows checked")
        if peak is not None:
            details.append(f"peak risk {peak}/100")
        if dt_avg is not None and dt_avg > 0:
            details.append(f"avg downtime {dt_avg:.1f} min")
        detail_str = ", ".join(details) if details else "all tracked signals within normal band"

        recs.append(
            {
                "action_id": f"REC-{entity_id}-MON",
                "category": "Routine Check",
                "priority": "LOW",
                "title": f"Keep routine check on {top_ent or entity_id}" + (f" (peak risk {peak}/100)" if peak is not None else ""),
                "description": (
                    f"No limit breaches found for {entity_id} ({detail_str}). "
                    "Continue normal shift logbook checks and scheduled preventive inspection."
                ),
                "responsible_team": "Control Room Team",
                "expected_benefit": "Maintains steady output and avoids unnecessary stoppages.",
                "recommended_deadline": "Next shift review",
            }
        )

    return recs
