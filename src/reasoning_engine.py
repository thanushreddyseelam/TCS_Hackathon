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
    """Construct rich, accurate cross-signal reasoning directly from the line's live signals."""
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
    crew = f"{line_row['assigned_crew']}/{line_row['required_crew']}"
    keywords = line_row.get("matched_keywords", [])
    notes = line_row.get("recent_notes", [])
    latest_note = notes[-1]["note_text"] if notes else "No recent operator notes."

    if prob_pct < 35.0:
        return {
            "source": "Multi-Signal Hybrid Engine (Local)",
            "root_cause_synthesis": (
                f"All telemetry, inventory ({raw_buf}h buffer, {stock} spare kits), and operator logs indicate "
                f"stable operation ({temp}°C, {vib} mm/s vibration, {scrap}% scrap)."
            ),
            "predicted_cascade": "No disruption cascade projected within the next 8+ hours under current load.",
            "evidence_tags": ["Telemetry Nominal", f"Buffer {raw_buf}h", f"Crew {crew}"],
            "role_views": {
                "plant_manager": {
                    "headline": f"On-schedule for {impact['customer_order_id']} ({impact['delivery_deadline_hours']}h SLA buffer).",
                    "recommended_actions": [
                        "Keep standard shift allocation; no overtime needed.",
                        "Use line as backup capacity if higher-risk lines require order split.",
                    ],
                },
                "shift_supervisor": {
                    "headline": f"Full crew ({crew}) operating at baseline cycle speed.",
                    "recommended_actions": [
                        "Maintain standard 2-hour quality spot checks.",
                        "Confirm next shift handover checklist 15 minutes early.",
                    ],
                },
                "maintenance_team": {
                    "headline": "Routine preventive schedule only; zero anomaly flags.",
                    "recommended_actions": [
                        "Continue scheduled end-of-shift lubrication check.",
                        "Verify spare kit count remains >= 3 units.",
                    ],
                },
            },
        }

    # Build dynamic cross-signal synthesis for elevated/critical lines
    signals: list[str] = []
    evidence_tags: list[str] = []

    if vib >= 3.8 or temp >= 72.0:
        signals.append(f"telemetry stress ({temp}°C, {vib} mm/s vibration)")
        evidence_tags.append(f"Vib {vib} mm/s / {temp}°C")
    if press <= 5.2:
        signals.append(f"coolant pressure drop ({press} bar)")
        evidence_tags.append(f"Pressure {press} bar")
    if stock <= 1:
        signals.append(f"critical spare shortage ({stock} '{part_name}' left)")
        evidence_tags.append(f"Spare Stock: {stock}")
    if raw_buf <= 2.5 or sup_delay >= 1.5:
        signals.append(f"material buffer at {raw_buf}h with {sup_delay}h supplier delay")
        evidence_tags.append(f"Buffer {raw_buf}h / Delay {sup_delay}h")
    if scrap >= 2.5 or fatigue >= 0.65:
        signals.append(f"scrap climbing to {scrap}% alongside shift fatigue ({fatigue:.2f}) & crew {crew}")
        evidence_tags.append(f"Scrap {scrap}% / Crew {crew}")
    if keywords:
        signals.append(f"operator notes flagging [{', '.join(keywords[:4])}]")
        evidence_tags.append(f"NLP Flags: {', '.join(keywords[:3])}")

    if not signals:
        signals.append(f"combined drift across cycle time (+{line_row['cycle_time_drift_pct']}%) and quality logs")

    synthesis = (
        f"Predicted {cause} ({prob_pct}% risk, ~{ttd}h to stoppage) driven by "
        + " + ".join(signals)
        + f'. Latest floor log: "{latest_note}"'
    )

    if cause == "Mechanical Failure":
        cascade = (
            f"If unmitigated for {ttd}h, bearing/drive seizure will halt {impact['line_name']}, "
            f"triggering ₹{impact['gross_exposure_inr']/100000:.2f}L loss and breaching {impact['customer_order_id']}."
        )
    elif cause == "Material Shortage":
        cascade = (
            f"Line starves in ~{min(ttd, raw_buf):.1f}h before delayed supplier arrival ({sup_delay}h), "
            f"causing idle crew cost and ₹{impact['sla_penalty_per_hour_inr']/100000:.2f}L/hr export SLA penalty."
        )
    elif cause == "Electrical/Sensor Fault":
        cascade = (
            f"Thermal runaway / coolant drop within {ttd}h risks controller trip and thermal scrap batch loss "
            f"worth ₹{impact['gross_exposure_inr']/100000:.2f}L."
        )
    else:
        cascade = (
            f"Quality drift ({scrap}% scrap) and crew fatigue will force an unscheduled calibration hold within {ttd}h, "
            f"putting {impact['customer_order_id']} deadline at risk."
        )

    return {
        "source": "Multi-Signal Hybrid Engine (Local)",
        "root_cause_synthesis": synthesis,
        "predicted_cascade": cascade,
        "evidence_tags": evidence_tags[:5],
        "role_views": {
            "plant_manager": {
                "headline": (
                    f"₹{impact['priority_score_inr']/100000:.2f}L weighted risk on {impact['customer_order_id']} "
                    f"(SLA deadline: {impact['delivery_deadline_hours']}h)."
                ),
                "recommended_actions": [
                    f"Approve ₹{impact['overtime_cost_4h_inr']:,.0f} standby shift buffer to protect SLA (saves ~₹{impact['potential_savings_inr']/100000:.2f}L).",
                    f"Reallocate urgent batch quota to {'standby sub-assembly cell' if line_row['line_id'] == 'LINE_D' else 'nominal Line D'} if stoppage exceeds {ttd}h.",
                    "Expedite emergency procurement / courier for zero-stock critical spares." if stock == 0 else "Lock priority dispatch slot once mitigation clears.",
                ],
            },
            "shift_supervisor": {
                "headline": (
                    f"Crew {crew}, {raw_buf}h material buffer, cycle drift +{line_row['cycle_time_drift_pct']}%."
                ),
                "recommended_actions": [
                    "Slow feed rate by 10% and build upstream WIP buffer immediately.",
                    "Rotate fatigued operators or pull 1 float technician from Line D." if line_row["assigned_crew"] < line_row["required_crew"] or fatigue >= 0.6 else "Run 15-minute in-process dimensional inspection until maintenance clears.",
                    f"Stage alternate raw material lot before {raw_buf}h buffer depletes." if raw_buf <= 3.0 else "Log mid-shift handover calibration check.",
                ],
            },
            "maintenance_team": {
                "headline": (
                    f"Probable {cause} in ~{ttd}h | Spare '{part_name}' stock: {stock}."
                ),
                "recommended_actions": [
                    f"Inspect motor/spindle & coolant circuit immediately (Temp {temp}°C, Vib {vib} mm/s, Pressure {press} bar).",
                    f"Source emergency '{part_name}' from Plant Store B (local crib stock is {stock})." if stock <= 1 else f"Reserve 1 '{part_name}' kit at line side for rapid swap.",
                    f"Corroborate operator report: \"{latest_note[:90]}\"",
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
