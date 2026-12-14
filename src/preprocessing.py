"""Explicit Data Preprocessing & Multi-Dataset Feature Extraction Pipeline.

1. Normalizes inconsistent timestamps -> ISO-8601 IST (+05:30)
2. Standardizes messy downtime reason codes -> canonical categories
3. Imputes missing telemetry pings & clips sensor spikes per line
4. Scores unstructured operator/maintenance notes via domain NLP lexicons
5. Produces the unified feature vector feeding all 3 real-dataset ML models
   (Microsoft PdM, UCI AI4I 2020, and HuggingFace MFG005)
"""

from __future__ import annotations

from dataclasses import dataclass, asdict
from datetime import datetime, timedelta, timezone
import re
from typing import Any
import numpy as np
import pandas as pd


IST_TZ = timezone(timedelta(hours=5, minutes=30))

DOWNTIME_NORMALIZATION_MAP: dict[str, str] = {
    "mech_fail": "Mechanical Failure",
    "m-fail": "Mechanical Failure",
    "mechanical": "Mechanical Failure",
    "bearing_jam": "Mechanical Failure",
    "mech-err": "Mechanical Failure",
    "mat_short": "Material Shortage",
    "no stock": "Material Shortage",
    "sup_delay": "Material Shortage",
    "mat_wait": "Material Shortage",
    "shortage": "Material Shortage",
    "elec_trip": "Electrical/Sensor Fault",
    "voltdrop": "Electrical/Sensor Fault",
    "sensor_err": "Electrical/Sensor Fault",
    "pwr_fluc": "Electrical/Sensor Fault",
    "qual_hold": "Quality/Calibration Hold",
    "scrapspike": "Quality/Calibration Hold",
    "rework": "Quality/Calibration Hold",
    "cal_drift": "Quality/Calibration Hold",
    "none": "Nominal",
    "ok": "Nominal",
    "nominal": "Nominal",
    "n/a": "Nominal",
    "": "Nominal",
}

NLP_LEXICONS: dict[str, dict[str, float]] = {
    "mech": {
        "grinding": 0.45,
        "bearing": 0.35,
        "vibration": 0.30,
        "knocking": 0.40,
        "noise": 0.25,
        "slipping": 0.30,
        "jam": 0.35,
        "jamming": 0.38,
        "spindle": 0.25,
        "stock is at 0": 0.35,
    },
    "mat": {
        "delayed": 0.35,
        "delay": 0.30,
        "down to": 0.35,
        "shortage": 0.40,
        "vendor": 0.20,
        "shipment": 0.25,
        "stuck": 0.30,
        "foil": 0.20,
        "urgent": 0.25,
    },
    "elec": {
        "overheat": 0.45,
        "overheating": 0.45,
        "coolant": 0.30,
        "pressure dropped": 0.40,
        "thermal": 0.35,
        "alarm": 0.35,
        "sparks": 0.35,
        "voltage": 0.35,
    },
    "qual": {
        "drift": 0.35,
        "drifting": 0.35,
        "calibration": 0.35,
        "rework": 0.40,
        "scrap": 0.40,
        "spatter": 0.30,
        "trainees": 0.25,
        "handover delayed": 0.30,
        "erratic": 0.35,
    },
}


def normalize_timestamp(raw_value: Any) -> str:
    """Parse heterogeneous timestamp formats into canonical ISO-8601 IST string."""
    s = str(raw_value).strip()
    if re.fullmatch(r"\d{10}(\.\d+)?", s):
        dt = datetime.fromtimestamp(float(s), tz=timezone.utc).astimezone(IST_TZ)
        return dt.isoformat(timespec="seconds")

    if "T" in s and (s.endswith("Z") or "+" in s[10:] or "-" in s[10:]):
        dt = datetime.fromisoformat(s.replace("Z", "+00:00"))
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=IST_TZ)
        return dt.astimezone(IST_TZ).isoformat(timespec="seconds")

    for fmt in ("%d/%m/%Y %I:%M %p", "%b %d %Y %H:%M", "%Y-%m-%d %H:%M:%S"):
        try:
            dt = datetime.strptime(s, fmt).replace(tzinfo=IST_TZ)
            return dt.isoformat(timespec="seconds")
        except ValueError:
            continue

    parsed = pd.to_datetime(s, utc=True)
    return parsed.tz_convert(IST_TZ).isoformat(timespec="seconds")


def normalize_downtime_code(raw_code: Any) -> str:
    """Map inconsistent downtime reason codes into standard operational categories."""
    if raw_code is None or (isinstance(raw_code, float) and np.isnan(raw_code)):
        return "Nominal"
    return DOWNTIME_NORMALIZATION_MAP.get(str(raw_code).strip().lower(), "Other Operational Hold")


def score_operator_notes(notes: list[str]) -> dict[str, Any]:
    """Extract normalized severity scores [0, 1] and matched keywords from operator notes."""
    combined = " ".join(notes).lower()
    scores: dict[str, float] = {}
    matched_keywords: list[str] = []

    for domain, lexicon in NLP_LEXICONS.items():
        total = 0.0
        for kw, weight in lexicon.items():
            if re.search(rf"\b{re.escape(kw)}\b", combined):
                total += weight
                if kw not in matched_keywords:
                    matched_keywords.append(kw)
        scores[f"text_{domain}_score"] = round(float(min(1.0, total)), 3)

    return {**scores, "matched_keywords": matched_keywords}


@dataclass
class PreprocessingAudit:
    total_raw_records: int
    timestamps_normalized: int
    downtime_codes_standardized: int
    missing_values_imputed: int
    sensor_outliers_clipped: int
    lines_grouped: int
    timestamp_samples: list[dict[str, str]]
    downtime_samples: list[dict[str, str]]
    anomaly_cleanups: list[dict[str, Any]]

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


def preprocess_plant_tables(
    tables: dict[str, pd.DataFrame],
) -> tuple[dict[str, pd.DataFrame], pd.DataFrame, PreprocessingAudit]:
    """Clean all 5 live tables and build unified feature rows for all 3 real-data models."""
    telemetry = tables["machine_telemetry"].copy()
    inventory = tables["material_inventory"].copy()
    shifts = tables["shift_schedules"].copy()
    quality = tables["quality_defect_logs"].copy()
    notes = tables["operator_notes"].copy()

    total_raw = sum(len(df) for df in tables.values())
    ts_count = 0
    ts_samples: list[dict[str, str]] = []
    anomaly_cleanups: list[dict[str, Any]] = []

    for name, df in [
        ("machine_telemetry", telemetry),
        ("material_inventory", inventory),
        ("shift_schedules", shifts),
        ("quality_defect_logs", quality),
        ("operator_notes", notes),
    ]:
        if "timestamp" in df.columns and len(df) > 0:
            raw_col = df["timestamp"].astype(str).tolist()
            clean_col = [normalize_timestamp(v) for v in raw_col]
            ts_count += len(clean_col)
            if len(ts_samples) < 5:
                ts_samples.append({"table": name, "raw": raw_col[0], "clean": clean_col[0]})
            df["timestamp"] = clean_col

    missing_imputed = 0
    outliers_clipped = 0
    bounds = {
        "air_temp_c": (10.0, 60.0),
        "process_temp_c": (15.0, 80.0),
        "vibration": (10.0, 90.0),
        "volt": (100.0, 260.0),
        "pressure": (40.0, 160.0),
        "cycle_time_s": (10.0, 200.0),
    }

    for col, (lo, hi) in bounds.items():
        outlier_mask = (telemetry[col] < lo) | (telemetry[col] > hi)
        if outlier_mask.any():
            for idx in telemetry[outlier_mask].index:
                raw_v = float(telemetry.loc[idx, col])
                line_id = str(telemetry.loc[idx, "line_id"])
                line_valid = telemetry.loc[
                    (telemetry["line_id"] == line_id) & (~outlier_mask) & telemetry[col].notna(), col
                ]
                replacement = round(float(line_valid.median()) if len(line_valid) else (lo + hi) / 2, 2)
                telemetry.loc[idx, col] = replacement
                outliers_clipped += 1
                anomaly_cleanups.append(
                    {"line_id": line_id, "field": col, "issue": "Sensor spike", "raw_value": raw_v, "clean_value": replacement}
                )

        na_mask = telemetry[col].isna()
        if na_mask.any():
            for idx in telemetry[na_mask].index:
                line_id = str(telemetry.loc[idx, "line_id"])
                line_valid = telemetry.loc[(telemetry["line_id"] == line_id) & telemetry[col].notna(), col]
                replacement = round(float(line_valid.median()) if len(line_valid) else (lo + hi) / 2, 2)
                telemetry.loc[idx, col] = replacement
                missing_imputed += 1
                anomaly_cleanups.append(
                    {"line_id": line_id, "field": col, "issue": "Missing ping (NaN)", "raw_value": "NaN", "clean_value": replacement}
                )

    telemetry = telemetry.sort_values(["line_id", "timestamp"]).reset_index(drop=True)
    quality = quality.sort_values(["line_id", "timestamp"]).reset_index(drop=True)

    raw_codes = quality["raw_downtime_code"].tolist()
    clean_codes = [normalize_downtime_code(c) for c in raw_codes]
    quality["downtime_category"] = clean_codes

    dt_samples: list[dict[str, str]] = []
    seen_pairs: set[tuple[str, str]] = set()
    for raw_c, clean_c in zip(raw_codes, clean_codes):
        pair = (str(raw_c), clean_c)
        if pair not in seen_pairs and str(raw_c).lower() not in {"none", "ok"}:
            seen_pairs.add(pair)
            dt_samples.append({"raw": str(raw_c), "standardized": clean_c})

    line_features: list[dict[str, Any]] = []
    line_ids = sorted(telemetry["line_id"].unique().tolist())

    for line_id in line_ids:
        t_df = telemetry[telemetry["line_id"] == line_id]
        q_df = quality[quality["line_id"] == line_id]
        inv_row = inventory[inventory["line_id"] == line_id].iloc[-1]
        sh_row = shifts[shifts["line_id"] == line_id].iloc[-1]
        n_df = notes[notes["line_id"] == line_id]

        latest_t = t_df.iloc[-1]
        latest_q = q_df.iloc[-1]

        # AI4I physical features
        air_c = float(latest_t["air_temp_c"])
        proc_c = float(latest_t["process_temp_c"])
        temp_diff_k = round(proc_c - air_c, 2)
        rpm = float(latest_t["rpm"])
        torque = float(latest_t["torque_nm"])
        wear = float(latest_t["tool_wear_min"])
        power_w = round(torque * rpm * (2.0 * np.pi / 60.0), 2)
        wear_torque = round(wear * torque, 1)

        # Microsoft PdM 24h rolling features
        volt_mean = float(t_df["volt"].mean())
        volt_std = float(t_df["volt"].std(ddof=0))
        rot_mean = float(rpm * 0.29)  # scale CNC/line rpm to PdM rotate range
        rot_std = float(t_df["rpm"].std(ddof=0) * 0.29)
        press_mean = float(t_df["pressure"].mean())
        press_std = float(t_df["pressure"].std(ddof=0))
        vib_mean = float(t_df["vibration"].mean())
        vib_std = float(t_df["vibration"].std(ddof=0))
        err_counts = [int(latest_t[f"error{i}_24h"]) for i in range(1, 6)]
        err_total = int(sum(err_counts))

        # MFG005 OEE & workforce features
        des_cyc = float(sh_row["designed_cycle_time_seconds"])
        act_cyc = float(latest_t["cycle_time_s"])
        cycle_drift_pct = max(0.0, ((act_cyc - des_cyc) / des_cyc) * 100.0)
        cycle_cov = float(t_df["cycle_time_s"].std(ddof=0) / max(1.0, t_df["cycle_time_s"].mean()))
        req_crew = max(1, int(sh_row["required_crew"]))
        assigned_crew = int(sh_row["assigned_crew"])
        crew_gap = max(0, req_crew - assigned_crew)

        note_texts = n_df["note_text"].astype(str).tolist()
        nlp = score_operator_notes(note_texts)

        line_features.append(
            {
                "line_id": line_id,
                "latest_timestamp": str(latest_t["timestamp"]),
                # UI display friendly fields
                "temp_c": round(proc_c, 2),
                "air_temp_c": round(air_c, 2),
                "process_temp_c": round(proc_c, 2),
                "temp_diff_k": temp_diff_k,
                "rpm": round(rpm, 1),
                "torque_nm": round(torque, 2),
                "power_w": power_w,
                "tool_wear_min": wear,
                "wear_torque": wear_torque,
                "type_code": float(latest_t["type_code"]),
                "vibration_mms": round(float(latest_t["vibration"]), 2),
                "coolant_pressure_bar": round(float(latest_t["pressure"]) / 16.0, 2),
                "cycle_time_drift_pct": round(cycle_drift_pct, 2),
                # PdM 24h fields
                "model_code": float(latest_t["model_code"]),
                "age": float(latest_t["machine_age"]),
                "volt_mean_24h": round(volt_mean, 2),
                "rotate_mean_24h": round(rot_mean, 2),
                "pressure_mean_24h": round(press_mean, 2),
                "vibration_mean_24h": round(vib_mean, 2),
                "volt_std_24h": round(volt_std, 2),
                "rotate_std_24h": round(rot_std, 2),
                "pressure_std_24h": round(press_std, 2),
                "vibration_std_24h": round(vib_std, 2),
                "error1_24h": err_counts[0],
                "error2_24h": err_counts[1],
                "error3_24h": err_counts[2],
                "error4_24h": err_counts[3],
                "error5_24h": err_counts[4],
                "error_total_24h": err_total,
                "days_since_maint": float(latest_t["days_since_maint"]),
                # MFG005 OEE & workforce fields
                "bottleneck_utilisation_pct": float(sh_row["bottleneck_utilisation_pct"]),
                "takt_time_seconds": float(sh_row["takt_time_seconds"]),
                "designed_cycle_time_seconds": des_cyc,
                "actual_cycle_time_avg_seconds": round(act_cyc, 2),
                "cycle_time_cov": round(cycle_cov, 4),
                "throughput_rate_ratio": round(des_cyc / max(1.0, act_cyc), 3),
                "wip_queue_avg_units": round(2.5 + cycle_drift_pct * 0.25, 2),
                "wip_queue_max_units": round(5.0 + cycle_drift_pct * 0.45, 1),
                "changeover_time_minutes": round(float(crew_gap * 8.0 + 10.0), 1),
                "oee_performance": float(sh_row["oee_performance"]),
                "oee_quality": float(sh_row["oee_quality"]),
                "defect_rate_ppm": float(sh_row["defect_rate_ppm"]),
                "first_pass_yield_pct": float(sh_row["first_pass_yield_pct"]),
                "equipment_age_years": float(latest_t["machine_age"]),
                "equipment_condition_score": round(max(2.5, 9.2 - float(latest_t["days_since_maint"]) * 0.1), 2),
                "operator_utilisation_pct": round(min(98.0, 76.0 + crew_gap * 8.0), 1),
                "operator_skill_num": float(sh_row["operator_skill_num"]),
                "absenteeism_rate_pct": float(sh_row["absenteeism_rate_pct"]),
                "crew_gap": float(crew_gap),
                "overtime_hours": float(sh_row["overtime_hours"]),
                "energy_consumption_kwh": round(power_w * 0.12, 1),
                "peak_demand_kw": round(power_w * 0.025, 1),
                "coolant_consumption_litres": round(max(6.0, 26.0 - float(latest_t["pressure"]) * 0.12), 1),
                # Inventory & quality
                "spare_part_name": str(inv_row["spare_part_name"]),
                "spare_part_stock": float(inv_row["spare_part_stock"]),
                "raw_buffer_hours": float(inv_row["raw_buffer_hours"]),
                "supplier_delay_hours": float(inv_row["supplier_delay_hours"]),
                "assigned_crew": assigned_crew,
                "required_crew": req_crew,
                "operator_fatigue_idx": round(min(0.95, 0.30 + float(sh_row["absenteeism_rate_pct"]) * 0.04 + float(sh_row["overtime_hours"]) * 0.08), 2),
                "scrap_rate_pct": round(float(latest_q["scrap_rate_pct"]), 2),
                "dimensional_variance_mm": round(float(latest_q["dimensional_variance_mm"]), 3),
                "downtime_category": str(latest_q["downtime_category"]),
                "text_mech_score": nlp["text_mech_score"],
                "text_mat_score": nlp["text_mat_score"],
                "text_elec_score": nlp["text_elec_score"],
                "text_qual_score": nlp["text_qual_score"],
                "matched_keywords": nlp["matched_keywords"],
                "recent_notes": n_df.to_dict(orient="records"),
                "telemetry_series": [
                    {
                        "timestamp": str(r["timestamp"]),
                        "temp_c": round(float(r["process_temp_c"]), 2),
                        "vibration_mms": round(float(r["vibration"]), 2),
                        "pressure": round(float(r["pressure"]), 2),
                        "torque_nm": round(float(r["torque_nm"]), 2),
                        "cycle_time_s": round(float(r["cycle_time_s"]), 2),
                    }
                    for _, r in t_df.iterrows()
                ],
            }
        )

    cleaned_tables = {
        "machine_telemetry": telemetry,
        "material_inventory": inventory,
        "shift_schedules": shifts,
        "quality_defect_logs": quality,
        "operator_notes": notes,
    }
    audit = PreprocessingAudit(
        total_raw_records=total_raw,
        timestamps_normalized=ts_count,
        downtime_codes_standardized=len(clean_codes),
        missing_values_imputed=missing_imputed,
        sensor_outliers_clipped=outliers_clipped,
        lines_grouped=len(line_ids),
        timestamp_samples=ts_samples,
        downtime_samples=dt_samples[:6],
        anomaly_cleanups=anomaly_cleanups,
    )
    return cleaned_tables, pd.DataFrame(line_features), audit
