"""Hybrid Contextual AI Reasoning Engine (LLM API + Deterministic Multi-Signal Synthesis).

Combines predictive ML outputs with multi-table evidence (telemetry, inventory,
shift schedules, and unstructured operator notes) to generate:
- Root Cause Synthesis (cross-signal explanation)
- Predicted Cascade (what fails next if ignored)
- Role-Tailored Actions (Plant Manager, Shift Supervisor, Maintenance Team)

Includes automatic local deterministic synthesis fallback so campus Wi-Fi drops
or missing API keys never interrupt a live hackathon demo.
"""

from __future__ import annotations

import json
import os
from typing import Any
import urllib.request
import urllib.error


ROLE_PRIMARY_ACTIONS: dict[str, dict[str, str]] = {
    "plant_manager": {
        "label": "Plant Manager",
        "button_text": "Approve Overtime & Reallocate Order",
        "ticket_type": "Executive Order Reallocation",
    },
    "shift_supervisor": {
        "label": "Shift Supervisor",
        "button_text": "Reassign Crew & Buffer Line",
        "ticket_type": "Shift Floor Intervention",
    },
    "maintenance_team": {
        "label": "Maintenance Team",
        "button_text": "Dispatch Technician & Create Work Order",
        "ticket_type": "Priority Maintenance Work Order",
    },
}


def _build_deterministic_reasoning(line_row: dict[str, Any], pred: dict[str, Any], impact: dict[str, Any]) -> dict[str, Any]:
    """Construct clear, plain-English cross-signal reasoning from live signals and 3-model scores."""
    cause = pred["predicted_cause"]
    prob_pct = pred["disruption_probability_pct"]
    ttd = pred["estimated_ttd_hours"]
    temp = line_row["temp_c"]
    vib = line_row["vibration_mms"]
    press = line_row["coolant_pressure_bar"]
    stock = int(line_row["spare_part_stock"])
    part_name = line_row["spare_part_name"]
    raw_buf = line_row["raw_buffer_hours"]
    sup_delay = line_row["supplier_delay_hours"]
    scrap = line_row["scrap_rate_pct"]
    fatigue = line_row["operator_fatigue_idx"]
    err_total = int(line_row.get("error_total_24h", 0))
    days_maint = float(line_row.get("days_since_maint", 0.0))
    crew = f"{line_row['assigned_crew']}/{line_row['required_crew']}"
    keywords = line_row.get("matched_keywords", [])
    notes = line_row.get("recent_notes", [])
    latest_note = notes[-1]["note_text"] if notes else "No recent operator notes."

    if prob_pct < 32.0:
        return {
            "source": "Multi-Dataset AI Engine (PdM + AI4I + MFG005)",
            "root_cause_synthesis": (
                f"Sensors, OEE pace, and floor logs are all healthy ({temp}°C, {vib} vib, "
                f"{raw_buf}h material buffer, {err_total} errors in 24h, last maintenance {days_maint:.0f}d ago)."
            ),
            "predicted_cascade": "No stoppage expected in the next 12+ hours under normal load.",
            "evidence_tags": ["All Sensors Normal", f"{raw_buf}h Supply Buffer", f"Crew {crew}"],
            "role_views": {
                "plant_manager": {
                    "headline": f"On track for {impact['customer_order_id']} ({impact['delivery_deadline_hours']}h SLA margin).",
                    "recommended_actions": [
                        "Keep standard shift schedule — no overtime needed.",
                        "Use this line as backup capacity if another line slows down.",
                    ],
                },
                "shift_supervisor": {
                    "headline": f"Full crew ({crew}) running smoothly at target cycle speed.",
                    "recommended_actions": [
                        "Keep normal 2-hour quality checks on schedule.",
                        "Complete standard shift handover checklist 15 mins early.",
                    ],
                },
                "maintenance_team": {
                    "headline": f"Routine checks only (0 error alerts, maintained {days_maint:.0f} days ago).",
                    "recommended_actions": [
                        "Perform normal end-of-shift cleaning and lubrication.",
                        "Keep spare kit count above 3 units.",
                    ],
                },
            },
        }

    signals: list[str] = []
    evidence_tags: list[str] = []

    if vib >= 44.0 or temp >= 40.0 or line_row.get("torque_nm", 0) >= 55.0:
        signals.append(f"high mechanical stress ({temp}°C, {vib} vibration, {line_row.get('torque_nm', 0)} Nm torque)")
        evidence_tags.append(f"{temp}°C / Vib {vib}")
    if err_total >= 1:
        signals.append(f"{err_total} controller error alert(s) in 24h ({days_maint:.0f} days since last service)")
        evidence_tags.append(f"{err_total} Errors / {days_maint:.0f}d Maint")
    if press <= 5.5:
        signals.append(f"low hydraulic/coolant pressure ({press} bar)")
        evidence_tags.append(f"Pressure {press} bar")
    if stock <= 1:
        signals.append(f"low spare stock ({stock} '{part_name}' left)")
        evidence_tags.append(f"Spare Stock: {stock}")
    if raw_buf <= 2.5 or sup_delay >= 1.5:
        signals.append(f"only {raw_buf}h raw material left with {sup_delay}h delivery delay")
        evidence_tags.append(f"{raw_buf}h Buffer / {sup_delay}h Delay")
    if scrap >= 2.5 or fatigue >= 0.60:
        signals.append(f"quality scrap at {scrap}% with crew {crew}")
        evidence_tags.append(f"Scrap {scrap}% / Crew {crew}")
    if keywords:
        signals.append(f"floor notes flagging [{', '.join(keywords[:3])}]")
        evidence_tags.append(f"Note Alert: {', '.join(keywords[:2])}")

    if not signals:
        signals.append(f"cycle time slowing by +{line_row['cycle_time_drift_pct']}% alongside OEE drop")

    synthesis = (
        f"{cause} risk ({prob_pct}%, ~{ttd}h window) driven by "
        + " + ".join(signals)
        + f'. Floor log: "{latest_note}"'
    )

    if "Material" in cause:
        cascade = (
            f"Line will run out of stock in ~{min(ttd, raw_buf):.1f}h before the delayed truck arrives ({sup_delay}h), "
            f"causing idle labor and ₹{impact['sla_penalty_per_hour_inr']/100000:.2f}L/hr SLA penalty."
        )
    elif "OEE" in cause or "Quality" in cause:
        cascade = (
            f"Rising defect rate ({scrap}%) and cycle slowdown will trigger a quality hold within ~{ttd}h, "
            f"jeopardizing {impact['customer_order_id']}."
        )
    else:
        cascade = (
            f"If ignored for ~{ttd}h, component wear or thermal overload will force an unplanned stop, "
            f"risking ₹{impact['gross_exposure_inr']/100000:.2f}L in lost output and SLA penalties."
        )

    return {
        "source": "Multi-Dataset AI Engine (PdM + AI4I + MFG005)",
        "root_cause_synthesis": synthesis,
        "predicted_cascade": cascade,
        "evidence_tags": evidence_tags[:5],
        "role_views": {
            "plant_manager": {
                "headline": (
                    f"₹{impact['priority_score_inr']/100000:.2f}L at risk on {impact['customer_order_id']} "
                    f"(delivery due in {impact['delivery_deadline_hours']}h)."
                ),
                "recommended_actions": [
                    f"Approve ₹{impact['overtime_cost_4h_inr']:,.0f} standby shift buffer to protect delivery (saves ~₹{impact['potential_savings_inr']/100000:.2f}L).",
                    f"Shift urgent order volume to {'standby sub-assembly cell' if line_row['line_id'] == 'LINE_D' else 'healthy Line D'} if stoppage exceeds {ttd}h.",
                    "Expedite emergency spare courier now (local crib stock is 0)." if stock == 0 else "Confirm priority dispatch slot once floor clears.",
                ],
            },
            "shift_supervisor": {
                "headline": (
                    f"Crew {crew}, {raw_buf}h material buffer, cycle slowdown +{line_row['cycle_time_drift_pct']}%."
                ),
                "recommended_actions": [
                    "Slow machine feed by 10% and build upstream WIP buffer immediately.",
                    "Move 1 float operator from Line D to cover the crew gap." if line_row["assigned_crew"] < line_row["required_crew"] else "Run 15-minute quality spot checks until maintenance clears.",
                    f"Pull reserve material lot before {raw_buf}h buffer runs dry." if raw_buf <= 3.0 else "Complete mid-shift calibration verification.",
                ],
            },
            "maintenance_team": {
                "headline": (
                    f"{cause} predicted in ~{ttd}h | {err_total} errors in 24h | {days_maint:.0f}d since service."
                ),
                "recommended_actions": [
                    f"Inspect spindle, cooling & pressure lines immediately ({temp}°C, Vib {vib}, {press} bar).",
                    f"Request emergency '{part_name}' from Plant Store B (local stock: {stock})." if stock <= 1 else f"Stage 1 '{part_name}' kit at line side for fast swap.",
                    f"Verify operator report: \"{latest_note[:90]}\"",
                ],
            },
        },
    }


def _try_gemini_api(prompt: str) -> dict[str, Any] | None:
    """Optional live Gemini API enhancement if GEMINI_API_KEY is configured."""
    api_key = os.getenv("GEMINI_API_KEY", "").strip()
    if not api_key:
        return None
    url = (
        "https://generativelanguage.googleapis.com/v1beta/models/"
        f"gemini-2.5-flash:generateContent?key={api_key}"
    )
    payload = {
        "contents": [{"parts": [{"text": prompt}]}],
        "generationConfig": {"responseMimeType": "application/json", "temperature": 0.2},
    }
    req = urllib.request.Request(
        url,
        data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=4.5) as resp:
            data = json.loads(resp.read().decode("utf-8"))
            text = data["candidates"][0]["content"]["parts"][0]["text"]
            parsed = json.loads(text)
            if "root_cause_synthesis" in parsed and "role_views" in parsed:
                parsed["source"] = "Gemini Live LLM + Multi-Signal Context"
                return parsed
    except (urllib.error.URLError, KeyError, json.JSONDecodeError, TimeoutError):
        return None
    return None


def generate_line_reasoning(
    line_row: dict[str, Any],
    prediction: dict[str, Any],
    impact: dict[str, Any],
    use_live_llm: bool = False,
) -> dict[str, Any]:
    """Return contextual root-cause synthesis, cascade, and 3-persona actions."""
    if use_live_llm and prediction["disruption_probability"] >= 0.35:
        prompt = (
            "You are an industrial manufacturing AI co-pilot. Return valid JSON with keys: "
            "root_cause_synthesis (string), predicted_cascade (string), evidence_tags (list of 4 short strings), "
            "role_views (object with plant_manager, shift_supervisor, maintenance_team, each having headline and recommended_actions list of 2-3 steps). "
            f"Context: Line={impact['line_name']}, Risk={prediction['disruption_probability_pct']}%, "
            f"Cause={prediction['predicted_cause']}, TTD={prediction['estimated_ttd_hours']}h, "
            f"PriorityINR={impact['priority_score_inr']}, Temp={line_row['temp_c']}C, Vib={line_row['vibration_mms']}, "
            f"BufferH={line_row['raw_buffer_hours']}, SpareStock={line_row['spare_part_stock']}, "
            f"Notes={json.dumps(line_row.get('recent_notes', []))}."
        )
        llm_result = _try_gemini_api(prompt)
        if llm_result is not None:
            return llm_result

    return _build_deterministic_reasoning(line_row, prediction, impact)
