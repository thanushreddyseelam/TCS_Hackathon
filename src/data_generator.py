"""Live Plant State Generator Grounded in Real Public Manufacturing Datasets.

Creates the 5 messy multi-signal tables for the live Command Center using real
baseline signals and failure signatures drawn from:
- UCI AI4I 2020 (air/process temperature, RPM, torque, tool wear)
- Microsoft Azure PdM (volt, rotate, pressure, vibration, error1..5, days since maint)
- HuggingFace MFG005 (OEE performance/quality, bottleneck utilization, defect PPM, crew)

Messy timestamps, inconsistent downtime codes, missing values, and sensor spikes
are injected into the live feed so the preprocessing pipeline cleans them in real time.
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


def _format_messy_timestamp(dt: datetime, style_idx: int) -> str:
    style = style_idx % 4
    if style == 0:
        return dt.strftime("%d/%m/%Y %I:%M %p")
    if style == 1:
        return dt.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    if style == 2:
        return dt.strftime("%b %d %Y %H:%M")
    return str(int(dt.timestamp()))


def generate_live_plant_tables(base_time: datetime | None = None) -> dict[str, pd.DataFrame]:
    """Build 5 messy multi-signal tables for the initial live plant view."""
    if base_time is None:
        base_time = datetime(2026, 12, 14, 13, 15, 0, tzinfo=timezone(IST_OFFSET))

    rng = np.random.default_rng(42)

    telemetry_rows: list[dict[str, Any]] = []
    inventory_rows: list[dict[str, Any]] = []
    shift_rows: list[dict[str, Any]] = []
    quality_rows: list[dict[str, Any]] = []
    notes_rows: list[dict[str, Any]] = []

    line_configs = {
        "LINE_A": {
            # Moderate quality / OEE drift (AI4I moderate wear, PdM 1 error, MFG005 lower OEE)
            "air_temp_c": np.linspace(26.5, 29.2, 8),
            "process_temp_c": np.linspace(37.2, 39.8, 8),
            "rpm": np.linspace(1490.0, 1410.0, 8),
            "torque_nm": np.linspace(41.0, 48.5, 8),
            "tool_wear_min": 152.0,
            "type_code": 1.0,
            "volt": np.linspace(170.0, 174.0, 8),
            "pressure": np.linspace(100.0, 96.0, 8),
            "vib": np.linspace(39.5, 43.2, 8),
            "errors": (0, 0, 0, 0, 0),
            "days_since_maint": 9.0,
            "machine_age": 9.0,
            "model_code": 2.0,
            "bottleneck_util": 88.5,
            "takt_s": 40.0,
            "design_cycle_s": 37.5,
            "actual_cycle_s": np.linspace(38.0, 43.8, 8),
            "oee_perf": 0.74,
            "oee_qual": 0.955,
            "defect_ppm": 2400.0,
            "fpy": 95.8,
            "absenteeism": 8.4,
            "spare_stock": 3,
            "raw_buffer": 5.2,
            "sup_delay": 0.5,
            "crew_ratio": (6, 8),
            "skill_num": 1.0,
            "overtime": 2.0,
            "scrap": np.linspace(1.7, 3.8, 8),
            "dim_var": np.linspace(0.06, 0.15, 8),
            "dt_code": "ScrapSpike",
            "notes": [
                ("Shift Lead", "Cell 4 torque driver drifting slightly after shift swap; 2 trainees on station"),
                ("Operator", "Handover delayed 25 mins; rework rate ticking up on housing seals"),
            ],
        },
        "LINE_B": {
            # Material shortage + PdM error2/error3 warning + highest EU Air Freight SLA penalty!
            "air_temp_c": np.linspace(26.0, 28.4, 8),
            "process_temp_c": np.linspace(36.8, 38.6, 8),
            "rpm": np.linspace(1460.0, 1380.0, 8),
            "torque_nm": np.linspace(43.0, 51.0, 8),
            "tool_wear_min": 168.0,
            "type_code": 0.0,
            "volt": np.linspace(171.0, 181.0, 8),
            "pressure": np.linspace(102.0, 91.5, 8),
            "vib": np.linspace(40.2, 46.8, 8),
            "errors": (0, 1, 1, 0, 0),
            "days_since_maint": 34.0,
            "machine_age": 12.0,
            "model_code": 3.0,
            "bottleneck_util": 94.2,
            "takt_s": 26.0,
            "design_cycle_s": 25.0,
            "actual_cycle_s": np.linspace(25.2, 31.4, 8),
            "oee_perf": 0.68,
            "oee_qual": 0.962,
            "defect_ppm": 1850.0,
            "fpy": 96.4,
            "absenteeism": 6.5,
            "spare_stock": 1,
            "raw_buffer": 1.1,
            "sup_delay": 3.8,
            "crew_ratio": (5, 6),
            "skill_num": 1.0,
            "overtime": 1.5,
            "scrap": np.linspace(1.4, 2.7, 8),
            "dim_var": np.linspace(0.05, 0.11, 8),
            "dt_code": "sup_delay",
            "notes": [
                ("Material Handler", "URGENT: Blister foil roll buffer down to ~1.1h; vendor shipment delayed 3.8h at highway toll"),
                ("Operator", "Film tensioner slipping intermittently during high-speed export carton run"),
            ],
        },
        "LINE_C": {
            # Severe Mechanical + Heat Dissipation / Bearing Failure (high torque+wear, PdM errors+high vib, 0 spare kits)
            "air_temp_c": np.linspace(29.0, 34.2, 8),
            "process_temp_c": np.linspace(38.5, 42.1, 8),
            "rpm": np.linspace(1390.0, 1285.0, 8),
            "torque_nm": np.linspace(49.0, 66.5, 8),
            "tool_wear_min": 218.0,
            "type_code": 0.0,
            "volt": np.linspace(174.0, 192.0, 8),
            "pressure": np.linspace(98.0, 82.0, 8),
            "vib": np.linspace(43.0, 54.8, 8),
            "errors": (1, 2, 1, 0, 0),
            "days_since_maint": 56.0,
            "machine_age": 17.0,
            "model_code": 3.0,
            "bottleneck_util": 96.5,
            "takt_s": 95.0,
            "design_cycle_s": 92.0,
            "actual_cycle_s": np.linspace(92.0, 111.5, 8),
            "oee_perf": 0.63,
            "oee_qual": 0.938,
            "defect_ppm": 4100.0,
            "fpy": 92.5,
            "absenteeism": 5.0,
            "spare_stock": 0,
            "raw_buffer": 6.5,
            "sup_delay": 1.5,
            "crew_ratio": (5, 5),
            "skill_num": 2.0,
            "overtime": 3.0,
            "scrap": np.linspace(1.8, 5.1, 8),
            "dim_var": np.linspace(0.07, 0.24, 8),
            "dt_code": "mech_fail",
            "notes": [
                ("Operator", "Hearing grinding noise near main spindle motor 2 under heavy turbine cut"),
                ("Maintenance", "Vibration and spindle temp spiking; checked crib and spare bearing kit stock is at 0"),
            ],
        },
        "LINE_D": {
            # Healthy baseline across all 3 models
            "air_temp_c": np.linspace(24.8, 25.2, 8),
            "process_temp_c": np.linspace(35.6, 36.1, 8),
            "rpm": np.linspace(1540.0, 1555.0, 8),
            "torque_nm": np.linspace(36.0, 37.2, 8),
            "tool_wear_min": 42.0,
            "type_code": 2.0,
            "volt": np.linspace(168.0, 170.0, 8),
            "pressure": np.linspace(101.0, 102.0, 8),
            "vib": np.linspace(37.5, 38.6, 8),
            "errors": (0, 0, 0, 0, 0),
            "days_since_maint": 4.0,
            "machine_age": 4.0,
            "model_code": 4.0,
            "bottleneck_util": 72.0,
            "takt_s": 56.0,
            "design_cycle_s": 54.0,
            "actual_cycle_s": np.linspace(53.8, 54.4, 8),
            "oee_perf": 0.91,
            "oee_qual": 0.994,
            "defect_ppm": 320.0,
            "fpy": 99.3,
            "absenteeism": 1.5,
            "spare_stock": 5,
            "raw_buffer": 11.0,
            "sup_delay": 0.0,
            "crew_ratio": (6, 6),
            "skill_num": 2.0,
            "overtime": 0.0,
            "scrap": np.linspace(0.5, 0.7, 8),
            "dim_var": np.linspace(0.02, 0.03, 8),
            "dt_code": "OK",
            "notes": [
                ("Operator", "Robotic weld tips dressed on schedule; all weld current curves nominal"),
                ("Shift Lead", "Full skilled crew present and buffer racks stocked for next 11 hours"),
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
    for line_id, cfg in line_configs.items():
        for step in range(8):
            ts = base_time - timedelta(minutes=15 * (7 - step))
            raw_ts = _format_messy_timestamp(ts, style_counter)
            style_counter += 1

            proc_temp = float(cfg["process_temp_c"][step] + rng.normal(0, 0.15))
            air_temp = float(cfg["air_temp_c"][step] + rng.normal(0, 0.12))
            vib_val = float(cfg["vib"][step] + rng.normal(0, 0.45))
            volt_val = float(cfg["volt"][step] + rng.normal(0, 1.2))
            press_val = float(cfg["pressure"][step] + rng.normal(0, 0.8))
            rpm_val = float(cfg["rpm"][step] + rng.normal(0, 8.0))
            torque_val = float(cfg["torque_nm"][step] + rng.normal(0, 0.5))
            cycle_val = float(cfg["actual_cycle_s"][step] + rng.normal(0, 0.35))

            # Inject deliberate messy anomalies on historical rows to prove preprocessing
            if line_id == "LINE_A" and step == 2:
                proc_temp = np.nan
            if line_id == "LINE_C" and step == 1:
                vib_val = 999.0

            telemetry_rows.append(
                {
                    "timestamp": raw_ts,
                    "line_id": line_id,
                    "air_temp_c": round(air_temp, 2),
                    "process_temp_c": round(proc_temp, 2) if not np.isnan(proc_temp) else np.nan,
                    "rpm": round(rpm_val, 1),
                    "torque_nm": round(torque_val, 2),
                    "tool_wear_min": cfg["tool_wear_min"],
                    "type_code": cfg["type_code"],
                    "volt": round(volt_val, 2),
                    "pressure": round(press_val, 2),
                    "vibration": round(vib_val, 2),
                    "cycle_time_s": round(cycle_val, 2),
                    "error1_24h": cfg["errors"][0],
                    "error2_24h": cfg["errors"][1],
                    "error3_24h": cfg["errors"][2],
                    "error4_24h": cfg["errors"][3],
                    "error5_24h": cfg["errors"][4],
                    "days_since_maint": cfg["days_since_maint"],
                    "machine_age": cfg["machine_age"],
                    "model_code": cfg["model_code"],
                }
            )

            quality_rows.append(
                {
                    "timestamp": _format_messy_timestamp(ts, style_counter + 1),
                    "line_id": line_id,
                    "scrap_rate_pct": round(float(cfg["scrap"][step] + rng.normal(0, 0.06)), 2),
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
                "operator_skill_num": cfg["skill_num"],
                "absenteeism_rate_pct": cfg["absenteeism"],
                "overtime_hours": cfg["overtime"],
                "bottleneck_utilisation_pct": cfg["bottleneck_util"],
                "takt_time_seconds": cfg["takt_s"],
                "designed_cycle_time_seconds": cfg["design_cycle_s"],
                "oee_performance": cfg["oee_perf"],
                "oee_quality": cfg["oee_qual"],
                "defect_rate_ppm": cfg["defect_ppm"],
                "first_pass_yield_pct": cfg["fpy"],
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


LIVE_DISRUPTION_PRESETS: dict[str, dict[str, Any]] = {
    "thermal_coolant_surge": {
        "label": "Line A: Thermal Dissipation Surge & Low Pressure",
        "line_id": "LINE_A",
        "air_temp_delta": 5.8,
        "process_temp_delta": 4.2,
        "rpm_delta": -140.0,
        "torque_delta": 14.5,
        "tool_wear_min": 212.0,
        "volt_delta": 16.0,
        "pressure_delta": -18.0,
        "vibration_delta": 9.5,
        "cycle_delta": 8.0,
        "errors": (1, 1, 1, 0, 0),
        "days_since_maint": 44.0,
        "spare_part_stock": 0,
        "raw_buffer_hours": 3.8,
        "supplier_delay_hours": 1.5,
        "assigned_crew": 6,
        "oee_performance": 0.58,
        "scrap_delta": 2.4,
        "dim_var_delta": 0.09,
        "raw_downtime_code": "VoltDrop",
        "note_role": "Maintenance",
        "note_text": "ALERT: Coolant pressure dropped sharply; cell sealer overheating and thermal alarm triggered",
    },
    "supplier_film_crisis": {
        "label": "Line B: Export Supply Cutoff & Tensioner Jam",
        "line_id": "LINE_B",
        "air_temp_delta": 3.5,
        "process_temp_delta": 2.8,
        "rpm_delta": -110.0,
        "torque_delta": 12.0,
        "tool_wear_min": 205.0,
        "volt_delta": 14.0,
        "pressure_delta": -10.0,
        "vibration_delta": 7.5,
        "cycle_delta": 9.5,
        "errors": (1, 2, 1, 0, 0),
        "days_since_maint": 48.0,
        "spare_part_stock": 0,
        "raw_buffer_hours": 0.5,
        "supplier_delay_hours": 5.2,
        "assigned_crew": 4,
        "oee_performance": 0.54,
        "scrap_delta": 2.6,
        "dim_var_delta": 0.08,
        "raw_downtime_code": "No Stock",
        "note_role": "Shift Lead",
        "note_text": "URGENT: Vendor shipment stuck 5.2h; blister foil down to 30 mins and carton feeder jamming repeatedly",
    },
    "weld_robot_drift": {
        "label": "Line D: Welding Electrode Wear & Overstrain Spike",
        "line_id": "LINE_D",
        "air_temp_delta": 6.4,
        "process_temp_delta": 4.9,
        "rpm_delta": -210.0,
        "torque_delta": 26.0,
        "tool_wear_min": 220.0,
        "volt_delta": 19.0,
        "pressure_delta": -15.0,
        "vibration_delta": 12.4,
        "cycle_delta": 12.0,
        "errors": (1, 2, 1, 1, 0),
        "days_since_maint": 52.0,
        "spare_part_stock": 1,
        "raw_buffer_hours": 7.0,
        "supplier_delay_hours": 0.5,
        "assigned_crew": 5,
        "oee_performance": 0.61,
        "scrap_delta": 4.6,
        "dim_var_delta": 0.17,
        "raw_downtime_code": "bearing_jam",
        "note_role": "Operator",
        "note_text": "Sparks erratic on Robot 3 wrist; loud knocking noise and weld spatter causing rework spike",
    },
}
