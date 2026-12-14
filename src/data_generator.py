"""Synthetic Plant Data Generator across 5 correlated manufacturing tables.

Generates:
1. Live multi-table snapshot (with intentional messy timestamps, downtime codes,
   missing values, and sensor spikes so the preprocessing pipeline is visibly exercised).
2. Historical labeled dataset (2,400 multi-signal windows) for training and
   evaluating the multi-signal ML models against a single-sensor baseline.
3. Live disruption injection scenarios for real-time demo triggering.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from typing import Any
import numpy as np
import pandas as pd


IST_OFFSET = timedelta(hours=5, minutes=30)


@dataclass(frozen=True)
class LineProfile:
    line_id: str
    line_name: str
    process_type: str
    units_per_hour: int
    unit_value_inr: float
    sla_penalty_per_hour_inr: float
    scrap_cost_per_unit_inr: float
    overtime_cost_4h_inr: float
    customer_order_id: str
    delivery_deadline_hours: float


LINE_PROFILES: dict[str, LineProfile] = {
    "LINE_A": LineProfile(
        line_id="LINE_A",
        line_name="Assembly Line A",
        process_type="EV Battery Pack Assembly",
        units_per_hour=95,
        unit_value_inr=2200.0,
        sla_penalty_per_hour_inr=240000.0,
        scrap_cost_per_unit_inr=850.0,
        overtime_cost_4h_inr=38000.0,
        customer_order_id="ORD-EV-8841 (Tier-1 OEM)",
        delivery_deadline_hours=4.5,
    ),
    "LINE_B": LineProfile(
        line_id="LINE_B",
        line_name="Packaging Line B",
        process_type="High-Speed Export Packaging",
        units_per_hour=140,
        unit_value_inr=1450.0,
        sla_penalty_per_hour_inr=310000.0,
        scrap_cost_per_unit_inr=420.0,
        overtime_cost_4h_inr=29000.0,
        customer_order_id="ORD-EXP-3092 (EU Air Freight)",
        delivery_deadline_hours=3.0,
    ),
    "LINE_C": LineProfile(
        line_id="LINE_C",
        line_name="CNC Precision Line C",
        process_type="5-Axis Turbine Housing",
        units_per_hour=38,
        unit_value_inr=4800.0,
        sla_penalty_per_hour_inr=185000.0,
        scrap_cost_per_unit_inr=1950.0,
        overtime_cost_4h_inr=44000.0,
        customer_order_id="ORD-AERO-512 (Turbine Batch)",
        delivery_deadline_hours=5.5,
    ),
    "LINE_D": LineProfile(
        line_id="LINE_D",
        line_name="Robotic Welding Line D",
        process_type="Chassis Frame Spot-Weld",
        units_per_hour=64,
        unit_value_inr=2600.0,
        sla_penalty_per_hour_inr=120000.0,
        scrap_cost_per_unit_inr=900.0,
        overtime_cost_4h_inr=32000.0,
        customer_order_id="ORD-CH-1174 (Regional Hub)",
        delivery_deadline_hours=8.0,
    ),
}


DOWNTIME_VARIANTS: dict[str, list[str]] = {
    "Mechanical Failure": ["mech_fail", "M-Fail", "Mechanical", "bearing_jam", "MECH-ERR"],
    "Material Shortage": ["mat_short", "No Stock", "sup_delay", "MAT_WAIT", "shortage"],
    "Electrical/Sensor Fault": ["elec_trip", "VoltDrop", "sensor_err", "PWR_FLUC"],
    "Quality/Calibration Hold": ["qual_hold", "ScrapSpike", "rework", "CAL_DRIFT"],
    "Nominal": ["none", "OK", "nominal", "N/A", ""],
}


def _format_messy_timestamp(dt: datetime, style_idx: int) -> str:
    """Emit intentionally inconsistent timestamp strings for preprocessing demo."""
    style = style_idx % 4
    if style == 0:
        return dt.strftime("%d/%m/%Y %I:%M %p")
    if style == 1:
        return dt.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    if style == 2:
        return dt.strftime("%b %d %Y %H:%M")
    return str(int(dt.timestamp()))


def generate_live_plant_tables(base_time: datetime | None = None) -> dict[str, pd.DataFrame]:
    """Create the 5 messy multi-signal tables for the initial live plant state.

    Scenarios encoded in the initial snapshot:
    - LINE_C (CNC Precision): Imminent bearing/spindle failure (high temp + vibration +
      "grinding noise near motor 2" + 0 spare bearings + high scrap drift).
    - LINE_B (Packaging): Moderate mechanical+material risk, YET highest Business Priority
      because EU Air Freight SLA penalty is ₹3.1L/hr and raw film buffer is only 1.8h.
    - LINE_A (Assembly): Moderate quality/shift fatigue drift (handover gap + scrap rising).
    - LINE_D (Robotic Welding): Healthy baseline operation.
    """
    if base_time is None:
        base_time = datetime(2026, 12, 14, 12, 30, 0, tzinfo=timezone(IST_OFFSET))

    rng = np.random.default_rng(42)

    telemetry_rows: list[dict[str, Any]] = []
    inventory_rows: list[dict[str, Any]] = []
    shift_rows: list[dict[str, Any]] = []
    quality_rows: list[dict[str, Any]] = []
    notes_rows: list[dict[str, Any]] = []

    # 8 time steps (every 15 mins for the past 2 hours) per line
    line_trajectories = {
        "LINE_A": {
            "temp": np.linspace(63.0, 70.2, 8),
            "vib": np.linspace(2.6, 3.7, 8),
            "amp": np.linspace(18.0, 21.5, 8),
            "cycle": np.linspace(37.5, 42.4, 8),
            "press": np.linspace(6.1, 5.6, 8),
            "spare_stock": 3,
            "raw_buffer": 5.2,
            "sup_delay": 0.5,
            "crew_ratio": (6, 8),
            "fatigue": 0.76,
            "handover": 28.0,
            "scrap": np.linspace(1.6, 4.3, 8),
            "dim_var": np.linspace(0.06, 0.17, 8),
            "dt_code": "ScrapSpike",
            "notes": [
                ("Shift Lead", "Cell 4 torque gun calibration drifting after morning shift swap"),
                ("Operator", "Handover delayed 28 mins; rework and scrap rising on trainee station"),
            ],
        },
        "LINE_B": {
            "temp": np.linspace(61.0, 66.5, 8),
            "vib": np.linspace(2.6, 3.5, 8),
            "amp": np.linspace(16.2, 19.2, 8),
            "cycle": np.linspace(25.0, 30.2, 8),
            "press": np.linspace(6.0, 5.6, 8),
            "spare_stock": 1,
            "raw_buffer": 1.1,
            "sup_delay": 3.8,
            "crew_ratio": (5, 6),
            "fatigue": 0.58,
            "handover": 15.0,
            "scrap": np.linspace(1.4, 2.7, 8),
            "dim_var": np.linspace(0.05, 0.11, 8),
            "dt_code": "sup_delay",
            "notes": [
                ("Material Handler", "URGENT: Blister foil roll critically low (~1.1h left); vendor shipment delayed 3.8h at highway toll"),
                ("Operator", "Film tensioner slipping during high-speed carton feed; shortage risk imminent"),
            ],
        },
        "LINE_C": {
            "temp": np.linspace(68.0, 89.4, 8),
            "vib": np.linspace(3.4, 7.6, 8),
            "amp": np.linspace(22.0, 31.8, 8),
            "cycle": np.linspace(92.0, 108.5, 8),
            "press": np.linspace(6.4, 4.2, 8),
            "spare_stock": 0,
            "raw_buffer": 6.5,
            "sup_delay": 1.5,
            "crew_ratio": (5, 5),
            "fatigue": 0.52,
            "handover": 10.0,
            "scrap": np.linspace(1.8, 5.1, 8),
            "dim_var": np.linspace(0.07, 0.24, 8),
            "dt_code": "mech_fail",
            "notes": [
                ("Operator", "Hearing slight grinding noise near main spindle motor 2 under heavy cut"),
                ("Maintenance", "Coolant pressure dropping; checked tool crib and spare bearing kit stock is at 0"),
            ],
        },
        "LINE_D": {
            "temp": np.linspace(57.5, 59.2, 8),
            "vib": np.linspace(1.8, 2.0, 8),
            "amp": np.linspace(15.0, 15.4, 8),
            "cycle": np.linspace(54.0, 54.6, 8),
            "press": np.linspace(6.4, 6.3, 8),
            "spare_stock": 5,
            "raw_buffer": 11.0,
            "sup_delay": 0.0,
            "crew_ratio": (6, 6),
            "fatigue": 0.25,
            "handover": 5.0,
            "scrap": np.linspace(0.5, 0.7, 8),
            "dim_var": np.linspace(0.02, 0.03, 8),
            "dt_code": "OK",
            "notes": [
                ("Operator", "Robotic weld tips dressed on schedule; all weld current curves nominal"),
                ("Shift Lead", "Full crew present and buffer racks stocked for next 11 hours"),
            ],
        },
    }

    spare_part_names = {
        "LINE_A": "Torque Driver Servo Kit",
        "LINE_B": "Heat-Seal Roll & Tensioner",
        "LINE_C": "Spindle Ceramic Bearing Kit",
        "LINE_D": "Weld Tip Electrode Pack",
    }

    style_counter = 0
    for line_id, cfg in line_trajectories.items():
        for step in range(8):
            ts = base_time - timedelta(minutes=15 * (7 - step))
            raw_ts = _format_messy_timestamp(ts, style_counter)
            style_counter += 1

            temp_val = float(cfg["temp"][step] + rng.normal(0, 0.35))
            vib_val = float(cfg["vib"][step] + rng.normal(0, 0.08))
            amp_val = float(cfg["amp"][step] + rng.normal(0, 0.25))
            cycle_val = float(cfg["cycle"][step] + rng.normal(0, 0.4))
            press_val = float(cfg["press"][step] + rng.normal(0, 0.06))

            # Inject realistic messy sensor artifacts on earlier rows to demonstrate cleaning
            if line_id == "LINE_A" and step == 2:
                temp_val = np.nan  # missing sensor ping
            if line_id == "LINE_C" and step == 1:
                vib_val = 999.0  # sensor spike outlier

            telemetry_rows.append(
                {
                    "timestamp": raw_ts,
                    "line_id": line_id,
                    "temp_c": round(temp_val, 2) if not np.isnan(temp_val) else np.nan,
                    "vibration_mms": round(vib_val, 2),
                    "motor_current_a": round(amp_val, 2),
                    "cycle_time_s": round(cycle_val, 2),
                    "coolant_pressure_bar": round(press_val, 2),
                }
            )

            quality_rows.append(
                {
                    "timestamp": _format_messy_timestamp(ts, style_counter + 1),
                    "line_id": line_id,
                    "scrap_rate_pct": round(float(cfg["scrap"][step] + rng.normal(0, 0.08)), 2),
                    "dimensional_variance_mm": round(float(cfg["dim_var"][step] + rng.normal(0, 0.005)), 3),
                    "raw_downtime_code": cfg["dt_code"] if step >= 5 else ("M-Fail" if line_id == "LINE_C" and step == 3 else "none"),
                }
            )

        inventory_rows.append(
            {
                "timestamp": _format_messy_timestamp(base_time, style_counter),
                "line_id": line_id,
                "spare_part_name": spare_part_names[line_id],
                "spare_part_stock": cfg["spare_stock"],
                "raw_buffer_hours": cfg["raw_buffer"],
                "supplier_delay_hours": cfg["sup_delay"],
            }
        )

        shift_rows.append(
            {
                "timestamp": _format_messy_timestamp(base_time - timedelta(minutes=30), style_counter + 2),
                "line_id": line_id,
                "shift_name": "Afternoon Shift B",
                "assigned_crew": cfg["crew_ratio"][0],
                "required_crew": cfg["crew_ratio"][1],
                "operator_fatigue_idx": cfg["fatigue"],
                "handover_gap_mins": cfg["handover"],
            }
        )

        for idx, (role, text) in enumerate(cfg["notes"]):
            notes_rows.append(
                {
                    "timestamp": _format_messy_timestamp(base_time - timedelta(minutes=25 - idx * 15), style_counter + idx),
                    "line_id": line_id,
                    "author_role": role,
                    "note_text": text,
                }
            )

    return {
        "machine_telemetry": pd.DataFrame(telemetry_rows),
        "material_inventory": pd.DataFrame(inventory_rows),
        "shift_schedules": pd.DataFrame(shift_rows),
        "quality_defect_logs": pd.DataFrame(quality_rows),
        "operator_notes": pd.DataFrame(notes_rows),
    }


def generate_historical_dataset(n_samples: int = 2400, seed: int = 123) -> pd.DataFrame:
    """Generate a realistic, non-trivial multi-signal historical dataset for ML training.

    Features combine:
    - Telemetry: temp_c, vibration_mms, motor_current_a, cycle_time_drift_pct, coolant_pressure_bar
    - Inventory: spare_part_stock, raw_buffer_hours, supplier_delay_hours
    - Workforce/Shift: crew_deficit_ratio, operator_fatigue_idx, handover_gap_mins
    - Quality: scrap_rate_pct, dimensional_variance_mm
    - Unstructured NLP signals: text_mech_score, text_mat_score, text_elec_score, text_qual_score

    Targets:
    - disrupted (0/1): whether a stoppage occurs within the next 6 hours
    - cause_category: 0=Nominal, 1=Mechanical Failure, 2=Material Shortage,
                      3=Electrical/Sensor Fault, 4=Quality/Calibration Hold
    - time_to_disruption_h: hours until stoppage (0.5 to 12.0; 12.0 if nominal)
    """
    rng = np.random.default_rng(seed)

    # Sample scenario regimes so classes are balanced and multi-signal interactions matter
    # 0: Nominal (45%), 1: Mechanical (18%), 2: Material (14%), 3: Electrical/Thermal (12%), 4: Quality/Shift (11%)
    regimes = rng.choice([0, 1, 2, 3, 4], size=n_samples, p=[0.45, 0.18, 0.14, 0.12, 0.11])

    temp_c = rng.normal(61.0, 4.0, n_samples)
    vibration_mms = rng.normal(2.2, 0.45, n_samples)
    motor_current_a = rng.normal(17.5, 2.0, n_samples)
    cycle_time_drift_pct = rng.normal(2.0, 2.5, n_samples)
    coolant_pressure_bar = rng.normal(6.1, 0.35, n_samples)

    spare_part_stock = rng.integers(2, 7, size=n_samples).astype(float)
    raw_buffer_hours = rng.uniform(5.0, 14.0, n_samples)
    supplier_delay_hours = rng.exponential(0.3, n_samples)

    crew_deficit_ratio = rng.choice([0.0, 0.0, 0.0, 0.15], size=n_samples)
    operator_fatigue_idx = rng.uniform(0.2, 0.55, n_samples)
    handover_gap_mins = rng.uniform(3.0, 12.0, n_samples)

    scrap_rate_pct = rng.uniform(0.4, 1.8, n_samples)
    dimensional_variance_mm = rng.uniform(0.02, 0.07, n_samples)

    text_mech_score = rng.uniform(0.0, 0.15, n_samples)
    text_mat_score = rng.uniform(0.0, 0.15, n_samples)
    text_elec_score = rng.uniform(0.0, 0.15, n_samples)
    text_qual_score = rng.uniform(0.0, 0.15, n_samples)

    # Apply multi-signal correlations per failure mode
    m1 = regimes == 1  # Mechanical Failure
    vibration_mms[m1] += rng.uniform(2.2, 5.2, m1.sum())
    temp_c[m1] += rng.uniform(10.0, 24.0, m1.sum())
    motor_current_a[m1] += rng.uniform(5.0, 13.0, m1.sum())
    cycle_time_drift_pct[m1] += rng.uniform(7.0, 18.0, m1.sum())
    spare_part_stock[m1] = rng.choice([0.0, 0.0, 1.0, 2.0], size=m1.sum())
    text_mech_score[m1] = rng.uniform(0.45, 1.0, m1.sum())

    m2 = regimes == 2  # Material Shortage
    raw_buffer_hours[m2] = rng.uniform(0.3, 2.8, m2.sum())
    supplier_delay_hours[m2] = rng.uniform(1.8, 6.5, m2.sum())
    cycle_time_drift_pct[m2] += rng.uniform(4.0, 14.0, m2.sum())
    crew_deficit_ratio[m2] = rng.choice([0.15, 0.2, 0.3], size=m2.sum())
    text_mat_score[m2] = rng.uniform(0.45, 1.0, m2.sum())

    m3 = regimes == 3  # Electrical / Thermal Fault
    temp_c[m3] += rng.uniform(16.0, 31.0, m3.sum())
    coolant_pressure_bar[m3] -= rng.uniform(1.3, 2.8, m3.sum())
    motor_current_a[m3] += rng.uniform(6.0, 15.0, m3.sum())
    text_elec_score[m3] = rng.uniform(0.45, 1.0, m3.sum())

    m4 = regimes == 4  # Quality / Shift Drift
    scrap_rate_pct[m4] = rng.uniform(2.8, 6.8, m4.sum())
    dimensional_variance_mm[m4] = rng.uniform(0.11, 0.28, m4.sum())
    operator_fatigue_idx[m4] = rng.uniform(0.62, 0.96, m4.sum())
    handover_gap_mins[m4] = rng.uniform(15.0, 40.0, m4.sum())
    crew_deficit_ratio[m4] = rng.choice([0.15, 0.25, 0.35], size=m4.sum())
    text_qual_score[m4] = rng.uniform(0.45, 1.0, m4.sum())

    # Add borderline near-miss cases in nominal regime so single-sensor threshold fails
    # (e.g., temporary temp bump with zero operator concern and healthy stock -> NOT disrupted)
    borderline = (regimes == 0) & (rng.random(n_samples) < 0.22)
    temp_c[borderline] += rng.uniform(6.0, 12.0, borderline.sum())
    vibration_mms[borderline] += rng.uniform(0.7, 1.5, borderline.sum())
    spare_part_stock[borderline] = rng.integers(3, 7, size=borderline.sum()).astype(float)

    # Latent multi-signal severity score determines ground-truth disruption + realistic boundary overlap
    latent_risk = (
        0.22 * np.clip((vibration_mms - 3.2) / 3.5, 0, 1.5)
        + 0.20 * np.clip((temp_c - 69.0) / 22.0, 0, 1.5)
        + 0.14 * np.clip((6.0 - coolant_pressure_bar) / 2.2, 0, 1.5)
        + 0.18 * np.clip((3.0 - raw_buffer_hours) / 2.5, 0, 1.3) * np.clip(supplier_delay_hours / 2.0, 0.2, 1.5)
        + 0.16 * np.clip((scrap_rate_pct - 2.3) / 3.5, 0, 1.5)
        + 0.12 * np.clip(operator_fatigue_idx - 0.55, 0, 0.5) * 2.0
        + 0.12 * np.clip((2.0 - spare_part_stock) / 2.0, 0, 1.0)
        + 0.26 * np.maximum.reduce([text_mech_score, text_mat_score, text_elec_score, text_qual_score])
        + rng.normal(0, 0.055, n_samples)
    )

    disrupted = (latent_risk >= 0.38).astype(int)
    cause_category = np.where(disrupted == 1, regimes, 0)
    # Fix rare edge case where regime=0 crossed threshold due to noise -> assign highest signal cause
    noise_pos = (disrupted == 1) & (cause_category == 0)
    if noise_pos.any():
        cause_category[noise_pos] = rng.choice([1, 2, 3, 4], size=noise_pos.sum())

    time_to_disruption_h = np.where(
        disrupted == 1,
        np.clip(8.5 - 8.2 * latent_risk + rng.normal(0, 0.35, n_samples), 0.5, 7.5),
        np.clip(11.5 - 2.0 * latent_risk + rng.normal(0, 0.4, n_samples), 8.5, 12.0),
    )

    return pd.DataFrame(
        {
            "temp_c": np.round(temp_c, 2),
            "vibration_mms": np.round(vibration_mms, 2),
            "motor_current_a": np.round(motor_current_a, 2),
            "cycle_time_drift_pct": np.round(cycle_time_drift_pct, 2),
            "coolant_pressure_bar": np.round(coolant_pressure_bar, 2),
            "spare_part_stock": spare_part_stock,
            "raw_buffer_hours": np.round(raw_buffer_hours, 2),
            "supplier_delay_hours": np.round(supplier_delay_hours, 2),
            "crew_deficit_ratio": np.round(crew_deficit_ratio, 3),
            "operator_fatigue_idx": np.round(operator_fatigue_idx, 3),
            "handover_gap_mins": np.round(handover_gap_mins, 1),
            "scrap_rate_pct": np.round(scrap_rate_pct, 2),
            "dimensional_variance_mm": np.round(dimensional_variance_mm, 3),
            "text_mech_score": np.round(text_mech_score, 3),
            "text_mat_score": np.round(text_mat_score, 3),
            "text_elec_score": np.round(text_elec_score, 3),
            "text_qual_score": np.round(text_qual_score, 3),
            "disrupted": disrupted,
            "cause_category": cause_category,
            "time_to_disruption_h": np.round(time_to_disruption_h, 2),
        }
    )


LIVE_DISRUPTION_PRESETS: dict[str, dict[str, Any]] = {
    "thermal_coolant_surge": {
        "label": "Line A: Sudden Thermal Surge + Coolant Drop + Handover Gap",
        "line_id": "LINE_A",
        "temp_delta": 19.5,
        "vibration_delta": 2.4,
        "amp_delta": 9.8,
        "cycle_delta": 8.5,
        "pressure_delta": -2.1,
        "spare_part_stock": 0,
        "raw_buffer_hours": 3.8,
        "supplier_delay_hours": 1.5,
        "assigned_crew": 6,
        "operator_fatigue_idx": 0.78,
        "scrap_delta": 2.1,
        "dim_var_delta": 0.09,
        "raw_downtime_code": "VoltDrop",
        "note_role": "Maintenance",
        "note_text": "ALERT: Coolant manifold pressure dropped sharply; battery cell sealer overheating and thermal alarm triggered",
    },
    "supplier_film_crisis": {
        "label": "Line B: Export Packaging Supply Cutoff + Feeder Jam",
        "line_id": "LINE_B",
        "temp_delta": 8.0,
        "vibration_delta": 2.1,
        "amp_delta": 4.2,
        "cycle_delta": 9.0,
        "pressure_delta": -0.6,
        "spare_part_stock": 0,
        "raw_buffer_hours": 0.6,
        "supplier_delay_hours": 5.2,
        "assigned_crew": 4,
        "operator_fatigue_idx": 0.71,
        "scrap_delta": 2.4,
        "dim_var_delta": 0.08,
        "raw_downtime_code": "No Stock",
        "note_role": "Shift Lead",
        "note_text": "URGENT: Supplier shipment stuck 5.2h; blister foil down to 35 mins and carton feeder jamming repeatedly",
    },
    "weld_robot_drift": {
        "label": "Line D: Welding Robot Electrode Wear + Scrap Spike",
        "line_id": "LINE_D",
        "temp_delta": 21.0,
        "vibration_delta": 3.8,
        "amp_delta": 11.5,
        "cycle_delta": 11.0,
        "pressure_delta": -1.4,
        "spare_part_stock": 1,
        "raw_buffer_hours": 7.0,
        "supplier_delay_hours": 0.5,
        "assigned_crew": 5,
        "operator_fatigue_idx": 0.74,
        "scrap_delta": 4.6,
        "dim_var_delta": 0.17,
        "raw_downtime_code": "bearing_jam",
        "note_role": "Operator",
        "note_text": "Sparks erratic on Robot 3 wrist; loud knocking noise and weld spatter causing rework spike",
    },
}
