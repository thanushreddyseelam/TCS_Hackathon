"""Hybrid Contextual AI Reasoning Engine (Dynamic Cause, Severity & Time-Aware).

Generates problem-specific, evolving natural language explanations and actions:
- "Why This Alert Triggered" (root_cause_synthesis)
- "Impact If Ignored" (predicted_cascade)
- "Recommended Steps" (tailored to Plant Manager, Shift Supervisor, Maintenance Team
  AND adapted dynamically to cause, time-to-disruption urgency, spare stock, and mitigation status)
"""

from __future__ import annotations

import json
import os
from typing import Any
import urllib.error
import urllib.request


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
    """Generate distinct, problem-specific explanations and role actions that evolve with signals."""
    cause = pred["predicted_cause"]
    prob_pct = pred["disruption_probability_pct"]
    ttd = pred["estimated_ttd_hours"]
    severity = impact["severity"]
    temp = line_row["temp_c"]
    vib = line_row["vibration_mms"]
    torque = float(line_row.get("torque_nm", 42.0))
    rpm = float(line_row.get("rpm", 1450.0))
    wear = float(line_row.get("tool_wear_min", 100.0))
    press = line_row["coolant_pressure_bar"]
    stock = int(line_row["spare_part_stock"])
    part_name = line_row["spare_part_name"]
    raw_buf = line_row["raw_buffer_hours"]
    sup_delay = line_row["supplier_delay_hours"]
    scrap = line_row["scrap_rate_pct"]
    oee_pct = round(float(line_row.get("oee_performance", 0.85)) * 100)
    fatigue = line_row["operator_fatigue_idx"]
    err_total = int(line_row.get("error_total_24h", 0))
    days_maint = float(line_row.get("days_since_maint", 0.0))
    crew = f"{line_row['assigned_crew']}/{line_row['required_crew']}"
    backup_hint = line_row.get("backup_line_hint", "standby sub-assembly cell")
    keywords = line_row.get("matched_keywords", [])
    notes = line_row.get("recent_notes", [])
    latest_note = notes[-1]["note_text"] if notes else "No recent floor notes."
    ts_short = str(line_row.get("latest_timestamp", ""))[11:16] or "live"
    risk_delta = float(line_row.get("risk_delta_pct", 0.0))
    prev_prob = float(line_row.get("prev_prob_pct", prob_pct))
    tick_num = int(line_row.get("sim_tick", 0))

    if risk_delta >= 0.4:
        trend_phrase = f"RISK INCREASED +{risk_delta:.1f}% ({prev_prob:.1f}% → {prob_pct:.1f}%)"
        trend_badge = f"↑ +{risk_delta:.1f}% Risk"
        cascade_prefix = f"Escalating trajectory (+{risk_delta:.1f}% since prior interval): "
    elif risk_delta <= -0.4:
        trend_phrase = f"RISK DECREASED {risk_delta:.1f}% ({prev_prob:.1f}% → {prob_pct:.1f}%)"
        trend_badge = f"↓ {risk_delta:.1f}% Risk"
        cascade_prefix = f"Easing trajectory ({risk_delta:.1f}% since prior interval), though residual risk remains: "
    else:
        trend_phrase = f"Risk steady at {prob_pct:.1f}%"
        trend_badge = "Steady"
        cascade_prefix = ""

    if severity == "Mitigating":
        return {
            "source": f"Dynamic Mitigation Tracker ({ts_short} IST · {trend_badge})",
            "root_cause_synthesis": (
                f"[{ts_short} · {trend_phrase}] Mitigation active for {cause} on {impact['line_name']}. "
                f"Readings now {temp}°C, {vib} vib, {raw_buf}h buffer, ₹{impact['priority_score_inr']/100000:.2f}L residual exposure."
            ),
            "predicted_cascade": (
                f"{cascade_prefix}Containment plan active — expected recovery saves ~{impact['potential_downtime_saved_h']}h "
                f"and protects {impact['customer_order_id']}."
            ),
            "evidence_tags": [trend_badge, "Mitigation Active", f"Temp {temp}°C", f"Vib {vib}"],
            "role_views": {
                "plant_manager": {
                    "headline": f"Escalation active on {impact['customer_order_id']}; tracking SLA recovery.",
                    "recommended_actions": [
                        f"Verify standby crew & reallocated capacity stay locked until {ts_short} check clears.",
                        f"Confirm {impact['customer_order_id']} dispatch window remains inside {impact['delivery_deadline_hours']}h SLA.",
                        "Close ticket once two consecutive 15-min sensor intervals stay nominal.",
                    ],
                },
                "shift_supervisor": {
                    "headline": f"Controlled run active ({crew} crew, {raw_buf}h buffer, {oee_pct}% OEE pace).",
                    "recommended_actions": [
                        "Maintain 10% reduced cycle pace until maintenance signs off.",
                        "Keep WIP buffer replenished and log 15-minute quality spot checks.",
                        "Prepare clean handover note for incoming shift supervisor.",
                    ],
                },
                "maintenance_team": {
                    "headline": f"Work order executing on {cause} ({err_total} errors in 24h).",
                    "recommended_actions": [
                        f"Verify stabilization below 39.5°C and vibration under 44.0 (currently {temp}°C / {vib}).",
                        f"Restock '{part_name}' crib inventory (current count: {stock}) before closing order.",
                        "Reset error counters and record post-service baseline signature.",
                    ],
                },
            },
        }

    if prob_pct < 32.0:
        return {
            "source": f"Multi-Dataset AI Engine ({ts_short} IST · {trend_badge})",
            "root_cause_synthesis": (
                f"[{ts_short} · {trend_phrase}] Telemetry, OEE ({oee_pct}%), and floor logs are healthy "
                f"({temp}°C, {vib} vib, {raw_buf}h buffer, {err_total} errors, serviced {days_maint:.0f}d ago)."
            ),
            "predicted_cascade": f"{cascade_prefix}Zero stoppage projected in the next 12+ hours under current load.",
            "evidence_tags": [trend_badge, "All Signals Nominal", f"OEE {oee_pct}%", f"{raw_buf}h Buffer"],
            "role_views": {
                "plant_manager": {
                    "headline": f"On schedule for {impact['customer_order_id']} ({impact['delivery_deadline_hours']}h SLA margin).",
                    "recommended_actions": [
                        "Maintain standard shift plan — zero overtime expenditure required.",
                        f"Keep {impact['line_name']} available as overflow capacity for higher-risk lines.",
                    ],
                },
                "shift_supervisor": {
                    "headline": f"Full crew ({crew}) running smoothly at {oee_pct}% OEE performance.",
                    "recommended_actions": [
                        "Continue standard 2-hour quality and dimensional spot checks.",
                        "Complete routine shift handover readiness check 15 mins early.",
                    ],
                },
                "maintenance_team": {
                    "headline": f"Healthy baseline (0 urgent alerts, serviced {days_maint:.0f}d ago).",
                    "recommended_actions": [
                        "Perform routine end-of-shift lubrication and wipe-down only.",
                        f"Verify '{part_name}' crib stock remains >= 3 units (currently {stock}).",
                    ],
                },
            },
        }

    # Build dynamic cross-signal root cause & time-aware urgency
    signals: list[str] = []
    evidence_tags: list[str] = []

    if temp >= 40.5 or vib >= 46.0 or torque >= 58.0:
        signals.append(f"mechanical/thermal load ({temp}°C, {vib} vib, {torque} Nm torque)")
        evidence_tags.append(f"{temp}°C / Vib {vib}")
    if err_total >= 1:
        signals.append(f"{err_total} controller error alert(s) in 24h ({days_maint:.0f}d since service)")
        evidence_tags.append(f"{err_total} Errors / {days_maint:.0f}d Maint")
    if press <= 5.4:
        signals.append(f"coolant/line pressure drop ({press} bar)")
        evidence_tags.append(f"Pressure {press} bar")
    if stock <= 1:
        signals.append(f"spare stock depleted ({stock} '{part_name}' left)")
        evidence_tags.append(f"Spares: {stock}")
    if raw_buf <= 2.5 or sup_delay >= 1.5:
        signals.append(f"raw buffer down to {raw_buf}h with {sup_delay}h vendor delay")
        evidence_tags.append(f"{raw_buf}h Buffer / {sup_delay}h Delay")
    if scrap >= 2.5 or oee_pct < 76:
        signals.append(f"OEE perf at {oee_pct}% and scrap climbing to {scrap}%")
        evidence_tags.append(f"OEE {oee_pct}% / Scrap {scrap}%")
    if keywords:
        signals.append(f"floor logs flagging [{', '.join(keywords[:3])}]")
        evidence_tags.append(f"NLP: {', '.join(keywords[:2])}")

    if not signals:
        signals.append(f"cycle slowdown (+{line_row['cycle_time_drift_pct']}%) and creeping wear ({wear:.0f} min)")

    urgency_tag = "IMMINENT" if ttd <= 2.5 else ("URGENT" if ttd <= 4.5 else "DEVELOPING")
    synthesis = (
        f"[{ts_short} · {trend_phrase} · {urgency_tag}] {cause} driven by "
        + " + ".join(signals)
        + f'. Latest note: "{latest_note}"'
    )
    if trend_badge != "Steady":
        evidence_tags.insert(0, trend_badge)

    # Cause-specific & severity-specific Cascade + Role Actions
    if "Material" in cause:
        starve_h = round(min(ttd, raw_buf), 1)
        cascade = (
            f"{cascade_prefix}Material starvation hits in ~{starve_h}h while vendor delivery is delayed {sup_delay}h — "
            f"idling {line_row['assigned_crew']} operators and incurring ₹{impact['sla_penalty_per_hour_inr']/100000:.2f}L/hr SLA penalty on {impact['customer_order_id']}."
        )
        pm_actions = [
            f"Authorize ₹{impact['overtime_cost_4h_inr']:,.0f} expedited spot-lot transfer or air courier to bridge the {sup_delay}h vendor gap (protects ~₹{impact['potential_savings_inr']/100000:.2f}L).",
            f"Pre-split {impact['customer_order_id']} rush pallets onto {backup_hint} if stock drops below 0.5h.",
            "Trigger vendor SLA penalty clause and lock alternate supplier replenishment slot.",
        ]
        ss_actions = [
            f"Throttle line speed by 12% immediately to stretch remaining {raw_buf}h material buffer until truck arrival.",
            f"Audit staging racks for partial/quarantined lots and reassign {line_row['assigned_crew']} operators cleanly during changeover.",
            "Verify film/feeder tensioner calibration before high-speed restart.",
        ]
        mt_actions = [
            f"Inspect feeder tensioner & jam sensors contributing to +{line_row['cycle_time_drift_pct']}% cycle drag.",
            f"Reserve {stock} '{part_name}' kit at line side (emergency restock needed if 0).",
            f"Clear {err_total} controller warning(s) and corroborate log: \"{latest_note[:75]}\"",
        ]
    elif "Heat" in cause or "Power" in cause or temp >= 41.5:
        cascade = (
            f"{cascade_prefix}Thermal/power runaway at {temp}°C ({rpm:.0f} RPM, {press} bar pressure) will trip drive protection within ~{ttd}h, "
            f"damaging work-in-progress and risking ₹{impact['gross_exposure_inr']/100000:.2f}L."
        )
        pm_actions = [
            f"Approve ₹{impact['overtime_cost_4h_inr']:,.0f} cool-down & shift recovery window now to avoid unplanned ₹{impact['gross_exposure_inr']/100000:.2f}L trip.",
            f"Route priority batch quota to {backup_hint} during thermal inspection.",
            "Authorize emergency chiller/coolant pump service callout.",
        ]
        ss_actions = [
            f"Step down spindle/line load by 15% immediately to drop process temp from {temp}°C toward 38°C.",
            "Inspect coolant flow valve & manifold gauge every 10 minutes until pressure recovers above 6.0 bar.",
            "Quarantine last 15 mins of output for heat-distortion QC check.",
        ]
        mt_actions = [
            f"Flush coolant heat-exchanger and check pump seal pressure (currently {press} bar at {temp}°C).",
            f"Inspect power bus/drive inverter for voltage spikes ({err_total} errors in 24h).",
            f"Verify '{part_name}' availability (stock: {stock}) and log thermal camera baseline.",
        ]
    elif "OEE" in cause or "Quality" in cause:
        cascade = (
            f"{cascade_prefix}Scrap rate ({scrap}%) and OEE slowdown ({oee_pct}%) will breach quality tolerance within ~{ttd}h, "
            f"forcing a batch rework hold and risking {impact['customer_order_id']}."
        )
        pm_actions = [
            f"Approve quality-hold rework buffer (₹{impact['overtime_cost_4h_inr']:,.0f}) to protect {impact['customer_order_id']} delivery.",
            f"Shift complex SKU tolerances to {backup_hint} while calibration resets.",
            "Review shift staffing skill mix — reduce trainee concentration on critical torque stations.",
        ]
        ss_actions = [
            f"Close the {line_row['required_crew'] - line_row['assigned_crew']} operator crew gap by pulling 1 senior technician from standby.",
            f"Mandate 100% first-off dimensional check every 15 mins while scrap is above 2.5% (currently {scrap}%).",
            "Cut handover delay and re-zero torque gun fixtures at station 4.",
        ]
        mt_actions = [
            f"Re-calibrate servo torque drivers and vision inspection sensors (dim variance {line_row['dimensional_variance_mm']}mm).",
            f"Check tool wear ({wear:.0f} min) and replace worn tips before exceeding 200 min.",
            f"Verify operator note: \"{latest_note[:75]}\"",
        ]
    else:
        # Mechanical / Bearing / Overstrain / Spindle Wear
        cascade = (
            f"{cascade_prefix}Progressive mechanical wear ({vib} vib, {torque} Nm torque, {wear:.0f} min tool wear) will cause bearing/spindle seizure in ~{ttd}h, "
            f"halting {impact['line_name']} for 4h+ (₹{impact['gross_exposure_inr']/100000:.2f}L impact)."
        )
        pm_actions = [
            f"Approve planned 45-min preventive stop + ₹{impact['overtime_cost_4h_inr']:,.0f} catch-up overtime (saves ~₹{impact['potential_savings_inr']/100000:.2f}L vs breakdown).",
            f"Expedite emergency courier for '{part_name}' (local crib stock: {stock}) and shift rush jobs to {backup_hint}.",
            f"Notify OEM customer on {impact['customer_order_id']} if downtime extends past {ttd}h.",
        ]
        ss_actions = [
            f"Reduce cutting feed/RPM from {rpm:.0f} RPM by 12% immediately to limit torque spikes ({torque} Nm).",
            "Build 30-min upstream WIP buffer before taking the line down for bearing swap.",
            f"Isolate noisy motor zone and keep {crew} crew ready for rapid changeover.",
        ]
        mt_actions = [
            f"Perform immediate vibration & acoustic check on main spindle/bearing ({vib} vib, {temp}°C, {days_maint:.0f}d since service).",
            f"Source emergency '{part_name}' from Plant Store B (crib stock is {stock}) and replace worn tooling ({wear:.0f} min).",
            f"Investigate floor log ({err_total} errors): \"{latest_note[:75]}\"",
        ]

    return {
        "source": f"Dynamic Multi-Dataset AI ({ts_short} IST)",
        "root_cause_synthesis": synthesis,
        "predicted_cascade": cascade,
        "evidence_tags": evidence_tags[:5],
        "role_views": {
            "plant_manager": {
                "headline": f"₹{impact['priority_score_inr']/100000:.2f}L at risk on {impact['customer_order_id']} (due in {impact['delivery_deadline_hours']}h).",
                "recommended_actions": pm_actions,
            },
            "shift_supervisor": {
                "headline": f"Crew {crew} • {raw_buf}h buffer • OEE {oee_pct}% • +{line_row['cycle_time_drift_pct']}% cycle drift.",
                "recommended_actions": ss_actions,
            },
            "maintenance_team": {
                "headline": f"{cause} in ~{ttd}h • {err_total} alerts • {days_maint:.0f}d since service.",
                "recommended_actions": mt_actions,
            },
        },
    }


def fmt_lakh(val: float) -> str:
    if val >= 100000:
        return f"₹{val/100000:.2f}L"
    return f"₹{val:,.0f}"


def _try_gemini_api(prompt: str) -> dict[str, Any] | None:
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
