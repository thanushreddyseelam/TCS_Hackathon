"""Intelligent chronological anomaly detection, exact trigger-time tracking, and XAI root cause engine."""

from __future__ import annotations

import re
from datetime import datetime, timezone
from typing import Any

import numpy as np
import pandas as pd
from sklearn.ensemble import IsolationForest
from sklearn.preprocessing import StandardScaler

from src.intelligence.business_impact import estimate_business_impact
from src.intelligence.recommendations import generate_recommendations

# Flexible column aliases for heterogeneous manufacturing CSV schemas
EXTENDED_COLUMN_ALIASES: dict[str, list[str]] = {
    "machine_id": [
        "machine_id", "machineid", "demo_asset_id", "asset_id",
        "equipment_id", "udi", "machine", "equipment",
    ],
    "production_line": [
        "production_line", "production_line_id", "line_id", "line", "cell_id",
    ],
    "timestamp": [
        "datetime", "timestamp", "recorded_at", "event_time",
        "shift_date", "date", "time",
    ],
    "temperature": [
        "process_temperature_k", "process_temperature", "machine_temperature",
        "temperature", "temp", "temp_c", "temperature_c", "avg_process_temperature_k",
    ],
    "air_temperature": [
        "air_temperature_k", "air_temperature", "ambient_temperature",
    ],
    "vibration": [
        "vibration", "vibration_rms", "vib", "avg_vibration", "vibration_mm_s",
    ],
    "pressure": [
        "pressure", "avg_pressure", "hydraulic_pressure", "pressure_bar",
    ],
    "volt": [
        "volt", "voltage", "avg_voltage", "supply_voltage",
    ],
    "rotational_speed": [
        "rotate", "rotational_speed", "rotational_speed_rpm", "rpm",
        "avg_rotation", "spindle_speed", "speed",
    ],
    "torque_nm": ["torque_nm", "torque", "avg_torque_nm"],
    "tool_wear_min": ["tool_wear_min", "tool_wear", "avg_tool_wear_min"],
    "downtime_minutes": [
        "downtime_minutes", "downtime_unplanned_minutes",
        "total_downtime_minutes", "downtime", "downtime_min",
    ],
    "planned_quantity": [
        "planned_quantity", "planned_production_quantity", "target_production",
    ],
    "actual_quantity": [
        "actual_quantity", "actual_production_quantity", "production_quantity", "actual_production",
    ],
    "defect_count": [
        "defect_count", "defective_units_produced", "total_defects", "defects", "scrap_count",
    ],
    "defect_rate_ppm": ["defect_rate_ppm"],
    "oee_overall": ["oee_overall", "oee", "avg_oee"],
    "material_available_pct": [
        "material_available_pct", "avg_material_available_pct", "material_availability", "material_pct",
    ],
    "planned_workforce": ["planned_workforce", "operator_headcount_planned"],
    "available_workforce": [
        "available_workforce", "operator_headcount_actual", "avg_available_workforce", "workforce_count",
    ],
    "hours_since_last_maint": ["hours_since_last_maint", "hours_since_maintenance"],
    "failure_flag": [
        "machine_failure", "failure_flag", "equipment_failure_flag", "disruption_flag", "failure",
    ],
}

METRIC_LABELS: dict[str, tuple[str, str, str]] = {
    # canonical_key: (readable_name, unit, root_cause_category)
    "temperature": ("Machine temperature", "deg", "machine_thermal"),
    "vibration": ("Vibration", "RMS", "machine_vibration"),
    "pressure": ("Pressure", "bar", "machine_pressure"),
    "volt": ("Voltage", "V", "machine_electrical"),
    "rotational_speed": ("Rotational speed", "RPM", "ml_failure_signal"),
    "torque_nm": ("Torque load", "Nm", "machine_overstrain"),
    "tool_wear_min": ("Tool wear", "min", "tool_wear"),
    "downtime_minutes": ("Machine downtime", "min", "downtime_spike"),
    "defect_count": ("Defect count", "units", "quality_deviation"),
    "defect_rate_ppm": ("Defect rate", "PPM", "quality_deviation"),
    "output_shortfall_pct": ("Production shortfall", "%", "production_efficiency"),
    "oee_overall": ("OEE efficiency", "%", "production_efficiency"),
    "material_available_pct": ("Material availability", "%", "material_shortage"),
    "workforce_coverage_pct": ("Workforce availability", "%", "workforce_shortage"),
    "hours_since_last_maint": ("Hours since maintenance", "hrs", "maintenance_overdue"),
}

_DIRECTION_HIGH = {
    "temperature", "vibration", "downtime_minutes", "defect_count",
    "defect_rate_ppm", "output_shortfall_pct", "torque_nm", "tool_wear_min", "hours_since_last_maint",
}
_DIRECTION_LOW = {"material_available_pct", "workforce_coverage_pct", "oee_overall"}
_DIRECTION_TWO_SIDED = {"volt", "pressure", "rotational_speed"}


def _norm_name(col: str) -> str:
    s = str(col).strip().lower()
    s = re.sub(r"\[.*?\]", "", s)
    return re.sub(r"[^a-z0-9]+", "_", s).strip("_")


def map_anomaly_columns(columns: list[str]) -> dict[str, str]:
    """Map raw CSV headers to canonical monitoring keys."""
    lookup = {_norm_name(c): c for c in columns}
    mapped: dict[str, str] = {}
    for canon, aliases in EXTENDED_COLUMN_ALIASES.items():
        for alias in aliases:
            if alias in lookup:
                mapped[canon] = lookup[alias]
                break
    if "machine_id" not in mapped and "production_line" in mapped:
        mapped["machine_id"] = mapped["production_line"]
    return mapped


def _format_ts_display(raw_val: Any, parsed_ts: pd.Timestamp | None, row_idx: int) -> str:
    if parsed_ts is not None and pd.notna(parsed_ts):
        return parsed_ts.strftime("%Y-%m-%d %H:%M:%S")
    if raw_val is not None and str(raw_val).strip() and str(raw_val).strip().lower() != "nan":
        return str(raw_val).strip()
    return f"Row #{row_idx + 1}"


def _format_duration(first_ts: pd.Timestamp | None, last_ts: pd.Timestamp | None, n_rows: int) -> str:
    if first_ts is not None and last_ts is not None and pd.notna(first_ts) and pd.notna(last_ts):
        delta = last_ts - first_ts
        total_min = int(round(delta.total_seconds() / 60.0))
        if total_min <= 0:
            return f"Single observation ({n_rows} record)"
        hours, mins = divmod(total_min, 60)
        if hours >= 24:
            days, rem_h = divmod(hours, 24)
            return f"{days}d {rem_h}h {mins}m ({n_rows} readings)"
        if hours > 0:
            return f"{hours}h {mins}m ({n_rows} readings)"
        return f"{mins} min ({n_rows} readings)"
    return f"{n_rows} consecutive record(s)"


def _compute_baselines(series: pd.Series, metric: str, dataset_series: pd.Series) -> dict[str, float]:
    """Build baseline stats preferring lower/healthy subset of machine history (fallback to dataset)."""
    clean = pd.to_numeric(series, errors="coerce").dropna()
    ds_clean = pd.to_numeric(dataset_series, errors="coerce").dropna()
    ref = clean if len(clean) >= 4 else ds_clean
    if ref.empty:
        return {"median": 0.0, "q1": 0.0, "q3": 0.0, "iqr": 0.0, "mean": 0.0, "std": 1.0, "n": 0}

    # For directional metrics with escalating ramps (e.g. normal 72,76 -> abnormal 84,91,95),
    # use the healthier half as baseline when possible so anomalies stand out against normal operation!
    if len(ref) >= 4:
        if metric in _DIRECTION_HIGH:
            base_ref = ref[ref <= float(ref.quantile(0.65))]
        elif metric in _DIRECTION_LOW:
            base_ref = ref[ref >= float(ref.quantile(0.35))]
        else:
            q10, q90 = float(ref.quantile(0.15)), float(ref.quantile(0.85))
            base_ref = ref[(ref >= q10) & (ref <= q90)]
        if len(base_ref) >= 2:
            ref = base_ref

    q1 = float(ref.quantile(0.25))
    q3 = float(ref.quantile(0.75))
    med = float(ref.median())
    mean = float(ref.mean())
    std = float(ref.std(ddof=1)) if len(ref) > 1 else 0.0
    return {
        "median": med,
        "q1": q1,
        "q3": q3,
        "iqr": max(0.0, q3 - q1),
        "mean": mean,
        "std": std,
        "n": int(len(ref)),
    }


def _evaluate_metric_deviation(
    metric: str,
    val: float,
    baseline: dict[str, float],
    temp_unit: str = "C",
) -> dict[str, Any] | None:
    """Return structured deviation if value significantly violates machine/engineering limits."""
    med = baseline["median"]
    std = baseline["std"]
    iqr = baseline["iqr"]

    # Practical minimum spread so steady healthy noise (e.g. 1.50 vs 1.54, or 0 vs 1 defect) never creates false alarms
    rel_floor = max(abs(med) * 0.12, 1.0)
    effective_std = max(std, iqr * 0.75, rel_floor * 0.45)
    z = (val - med) / effective_std if effective_std > 0 else 0.0

    # Minimum practical deviation above/below baseline required before Z-score alone can trigger
    min_practical_delta = {
        "temperature": 4.0,
        "vibration": 0.8 if med < 15.0 else 5.0,
        "pressure": 6.0,
        "volt": 8.0,
        "downtime_minutes": 15.0,
        "defect_count": 3.0,
        "defect_rate_ppm": 4000.0,
        "output_shortfall_pct": 10.0,
        "torque_nm": 8.0,
        "tool_wear_min": 25.0,
        "material_available_pct": 10.0,
        "workforce_coverage_pct": 10.0,
        "oee_overall": 10.0,
    }.get(metric, max(abs(med) * 0.15, 2.0))
    abs_delta = abs(val - med)

    # Configurable operational limits (supporting both Celsius ~20-120 and Kelvin ~290-330 scales)
    hard_warn, hard_crit, hard_low_warn, hard_low_crit = None, None, None, None
    if metric == "temperature":
        if temp_unit == "K":
            hard_warn, hard_crit = 312.5, 316.0
        else:
            hard_warn, hard_crit = 82.0, 90.0
    elif metric == "vibration":
        # Support both low-amplitude mm/s (1.5-2.5 normal -> >3.2 warn, >4.8 crit) and MS PdM RMS (35-45 -> >50 warn, >60 crit)
        if med < 15.0:
            hard_warn, hard_crit = 3.2, 4.8
        else:
            hard_warn, hard_crit = 50.0, 60.0
    elif metric == "downtime_minutes":
        hard_warn, hard_crit = 25.0, 60.0
    elif metric == "defect_count":
        hard_warn, hard_crit = max(5.0, med + 3 * effective_std), max(15.0, med + 5 * effective_std)
    elif metric == "defect_rate_ppm":
        hard_warn, hard_crit = 10000.0, 20000.0
    elif metric == "output_shortfall_pct":
        hard_warn, hard_crit = 15.0, 30.0
    elif metric == "torque_nm":
        hard_warn, hard_crit = 55.0, 65.0
    elif metric == "tool_wear_min":
        hard_warn, hard_crit = 180.0, 215.0
    elif metric == "material_available_pct":
        hard_low_warn, hard_low_crit = 85.0, 65.0
    elif metric == "workforce_coverage_pct":
        hard_low_warn, hard_low_crit = 85.0, 70.0
    elif metric == "oee_overall":
        hard_low_warn, hard_low_crit = 62.0, 48.0
    elif metric == "volt":
        if med > 100:
            hard_warn, hard_crit, hard_low_warn, hard_low_crit = 195.0, 205.0, 145.0, 135.0
    elif metric == "pressure":
        if 70.0 <= med <= 130.0:
            hard_warn, hard_crit, hard_low_warn, hard_low_crit = 118.0, 130.0, 85.0, 75.0

    severity = None
    direction = "abnormal"
    score = 0.0

    if metric in _DIRECTION_HIGH:
        pct_diff = (val - med) / max(abs(med), 1.0)
        if hard_crit is not None and val >= hard_crit:
            severity, direction, score = "CRITICAL", "high", max(4.0, abs(z))
        elif hard_warn is not None and val >= hard_warn:
            severity, direction, score = "HIGH", "high", max(2.8, abs(z))
        elif baseline["n"] >= 3 and z >= 3.8 and pct_diff >= 0.25 and abs_delta >= min_practical_delta:
            severity, direction, score = "CRITICAL", "high", abs(z)
        elif baseline["n"] >= 3 and z >= 2.5 and pct_diff >= 0.18 and abs_delta >= min_practical_delta:
            severity, direction, score = "MEDIUM", "high", abs(z)

    elif metric in _DIRECTION_LOW:
        pct_diff = (med - val) / max(abs(med), 1.0)
        if hard_low_crit is not None and val <= hard_low_crit:
            severity, direction, score = "CRITICAL", "low", max(4.0, abs(z))
        elif hard_low_warn is not None and val <= hard_low_warn:
            severity, direction, score = "HIGH", "low", max(2.8, abs(z))
        elif baseline["n"] >= 3 and z <= -3.5 and pct_diff >= 0.20 and abs_delta >= min_practical_delta:
            severity, direction, score = "HIGH", "low", abs(z)
        elif baseline["n"] >= 3 and z <= -2.5 and pct_diff >= 0.15 and abs_delta >= min_practical_delta:
            severity, direction, score = "MEDIUM", "low", abs(z)

    else:
        pct_diff = abs(val - med) / max(abs(med), 1.0)
        if (hard_crit is not None and val >= hard_crit) or (hard_low_crit is not None and val <= hard_low_crit):
            severity, direction, score = "CRITICAL", "high" if (hard_crit and val >= hard_crit) else "low", max(4.0, abs(z))
        elif (hard_warn is not None and val >= hard_warn) or (hard_low_warn is not None and val <= hard_low_warn):
            severity, direction, score = "HIGH", "high" if (hard_warn and val >= hard_warn) else "low", max(2.8, abs(z))
        elif baseline["n"] >= 3 and abs(z) >= 3.8 and pct_diff >= 0.20 and abs_delta >= min_practical_delta:
            severity, direction, score = "HIGH", "high" if z > 0 else "low", abs(z)
        elif baseline["n"] >= 3 and abs(z) >= 2.8 and pct_diff >= 0.15 and abs_delta >= min_practical_delta:
            severity, direction, score = "MEDIUM", "high" if z > 0 else "low", abs(z)

    if severity is None:
        return None

    label, raw_unit, category = METRIC_LABELS.get(metric, (metric, "", "ml_failure_signal"))
    unit = temp_unit if metric == "temperature" else raw_unit
    low_b = round(baseline["q1"] if baseline["iqr"] > 0 else med * 0.92, 2)
    high_b = round(baseline["q3"] if baseline["iqr"] > 0 else med * 1.08, 2)
    if metric in _DIRECTION_LOW and hard_low_warn is not None:
        baseline_str = f">={hard_low_warn:.0f}{unit} (typical {med:.1f}{unit})"
    elif metric in _DIRECTION_HIGH and low_b == high_b:
        baseline_str = f"{med:.2f} {unit}".strip()
    else:
        baseline_str = f"{low_b} - {high_b} {unit} (median {med:.2f})".strip()

    return {
        "metric": metric,
        "label": label,
        "category": category,
        "observed_value": round(val, 2),
        "unit": unit,
        "z_score": round(z, 2),
        "deviation_score": round(score, 2),
        "direction": direction,
        "severity": severity,
        "baseline_range": baseline_str,
        "baseline_median": round(med, 2),
        "factor_text": f"{label} {'dropped to' if direction == 'low' else 'reached'} {val:.2f} {unit} (normal {baseline_str})".strip(),
    }


def _activity_name(primary_metric: str, direction: str, n_metrics: int) -> str:
    names = {
        "temperature": "Abnormally high machine temperature",
        "vibration": "Excessive vibration",
        "pressure": "Unusual pressure drop" if direction == "low" else "Unusual pressure surge",
        "volt": "Voltage instability",
        "rotational_speed": "Unexpected rotational speed change",
        "torque_nm": "Excessive torque load",
        "tool_wear_min": "High cutting tool wear",
        "downtime_minutes": "Increased machine downtime",
        "defect_count": "Increasing defect count",
        "defect_rate_ppm": "Elevated defect rate",
        "output_shortfall_pct": "Sudden production reduction",
        "oee_overall": "Production efficiency (OEE) drop",
        "material_available_pct": "Low material availability",
        "workforce_coverage_pct": "Insufficient workforce availability",
        "hours_since_last_maint": "Overdue maintenance window",
        "isolation_forest": "Multi-sensor multivariate anomaly",
    }
    base = names.get(primary_metric, f"Abnormal {primary_metric.replace('_', ' ')}")
    if n_metrics >= 3:
        return f"{base} (+{n_metrics - 1} concurrent conditions)"
    return base


def _disruption_category(cat: str, n_metrics: int) -> str:
    if n_metrics >= 3:
        return "Multi-Factor Disruption Risk"
    mapping = {
        "machine_thermal": "Thermal / Cooling Anomaly",
        "machine_vibration": "Mechanical Vibration Anomaly",
        "machine_electrical": "Electrical Supply Anomaly",
        "machine_pressure": "Pressure System Anomaly",
        "machine_overstrain": "Mechanical Overstrain Risk",
        "tool_wear": "Tooling Degradation Risk",
        "downtime_spike": "Unplanned Downtime Disruption",
        "material_shortage": "Material Supply Shortage",
        "workforce_shortage": "Workforce Staffing Shortage",
        "quality_deviation": "Product Quality Deviation",
        "production_efficiency": "Production Output / OEE Reduction",
        "maintenance_overdue": "Maintenance Overdue Risk",
    }
    return mapping.get(cat, "Operational Anomaly")


def analyze_dataset_anomalies(
    df_raw: pd.DataFrame,
    dataset_name: str,
    dataset_id: str,
    ml_probs: np.ndarray | None = None,
    shap_by_row: dict[int, list[dict[str, Any]]] | None = None,
) -> dict[str, Any]:
    """Run full chronological anomaly detection, exact trigger timing, and XAI root-cause analysis."""
    detection_ts = datetime.now(timezone.utc).isoformat()
    if df_raw.empty:
        return {
            "dataset_id": dataset_id,
            "dataset_name": dataset_name,
            "detection_timestamp": detection_ts,
            "summary": {
                "total_records": 0,
                "machines_monitored": 0,
                "abnormal_events_detected": 0,
                "critical_alerts": 0,
                "high_alerts": 0,
                "machines_operating_normally": 0,
                "machines_with_anomalies": 0,
                "overall_status": "HEALTHY",
            },
            "anomaly_events": [],
            "machine_summaries": [],
            "machine_timelines": {},
            "column_mapping": {},
        }

    df = df_raw.copy()
    df["_source_row"] = np.arange(1, len(df) + 1)
    col_map = map_anomaly_columns(list(df.columns))

    ts_col = col_map.get("timestamp")
    if ts_col and ts_col in df.columns:
        df["_parsed_ts"] = pd.to_datetime(df[ts_col], errors="coerce")
        has_valid_ts = bool(df["_parsed_ts"].notna().any())
    else:
        df["_parsed_ts"] = pd.NaT
        has_valid_ts = False

    # Construct derived operational ratios so shortfall/workforce/OEE/temperature units behave consistently
    working_metrics: dict[str, pd.Series] = {}

    temp_unit = "C"
    if "temperature" in col_map:
        t_s = pd.to_numeric(df[col_map["temperature"]], errors="coerce")
        temp_unit = "K" if (not t_s.dropna().empty and float(t_s.dropna().median()) >= 150.0) else "C"
        working_metrics["temperature"] = t_s

    for direct_key in [
        "vibration", "pressure", "volt", "rotational_speed", "torque_nm",
        "tool_wear_min", "downtime_minutes", "defect_count", "defect_rate_ppm",
        "hours_since_last_maint", "material_available_pct",
    ]:
        if direct_key in col_map:
            s = pd.to_numeric(df[col_map[direct_key]], errors="coerce")
            if direct_key == "material_available_pct" and not s.dropna().empty and float(s.dropna().max()) <= 1.5:
                s = s * 100.0
            working_metrics[direct_key] = s

    if "oee_overall" in col_map:
        oee_s = pd.to_numeric(df[col_map["oee_overall"]], errors="coerce")
        if not oee_s.dropna().empty and float(oee_s.dropna().max()) <= 1.5:
            oee_s = oee_s * 100.0
        working_metrics["oee_overall"] = oee_s

    if "planned_quantity" in col_map and "actual_quantity" in col_map:
        pq = pd.to_numeric(df[col_map["planned_quantity"]], errors="coerce").replace(0, np.nan)
        aq = pd.to_numeric(df[col_map["actual_quantity"]], errors="coerce")
        shortfall = ((pq - aq) / pq * 100.0).clip(lower=0.0)
        working_metrics["output_shortfall_pct"] = shortfall

    if "available_workforce" in col_map and "planned_workforce" in col_map:
        pw = pd.to_numeric(df[col_map["planned_workforce"]], errors="coerce").replace(0, np.nan)
        aw = pd.to_numeric(df[col_map["available_workforce"]], errors="coerce")
        working_metrics["workforce_coverage_pct"] = (aw / pw) * 100.0

    # IsolationForest across available numerical metrics (supporting multivariate anomaly confirmation)
    iso_flags = np.zeros(len(df), dtype=bool)
    iso_scores = np.zeros(len(df), dtype=float)
    num_metric_keys = [k for k, s in working_metrics.items() if s.notna().sum() >= 6 and float(s.std(ddof=0) or 0.0) > 1e-6]
    if len(num_metric_keys) >= 2 and len(df) >= 10:
        mat = pd.DataFrame({k: working_metrics[k] for k in num_metric_keys})
        mat = mat.fillna(mat.median(numeric_only=True)).to_numpy(dtype=float)
        scaled = StandardScaler().fit_transform(mat)
        iso = IsolationForest(n_estimators=100, contamination=0.08, random_state=42)
        preds = iso.fit_predict(scaled)
        dec = -iso.decision_function(scaled)
        iso_scores = np.clip((dec + 0.15) / 0.35, 0.0, 1.0)
        # Only confirm IsolationForest outlier if at least one metric actually moved >= 2.2 sigma
        max_abs_z = np.max(np.abs(scaled), axis=1)
        iso_flags = (preds == -1) & (max_abs_z >= 2.4) & (dec > 0.04)

    # Sort globally while preserving original index to align ml_probs/iso_flags
    df["_iso_flag"] = iso_flags
    df["_iso_score"] = iso_scores
    df["_ml_prob"] = ml_probs[:len(df)] if ml_probs is not None and len(ml_probs) >= len(df) else 0.0

    machine_col = col_map.get("machine_id")
    line_col = col_map.get("production_line")
    if machine_col:
        df["_machine"] = df[machine_col].astype(str).replace({"nan": "UNASSIGNED", "": "UNASSIGNED"})
    else:
        df["_machine"] = "PLANT-ASSET-01"

    sev_rank = {"NORMAL": 0, "LOW": 1, "MEDIUM": 2, "HIGH": 3, "CRITICAL": 4}
    status_from_sev = {"NORMAL": "Normal", "LOW": "Warning", "MEDIUM": "Warning", "HIGH": "Critical", "CRITICAL": "Critical"}

    events_out: list[dict[str, Any]] = []
    machine_timelines: dict[str, list[dict[str, Any]]] = {}
    machine_summaries: list[dict[str, Any]] = []
    event_counter = 0

    for machine_id, grp in df.groupby("_machine", sort=True):
        if has_valid_ts:
            grp_sorted = grp.sort_values(["_parsed_ts", "_source_row"], na_position="last")
        else:
            grp_sorted = grp.sort_values("_source_row")

        line_val = (
            str(grp_sorted[line_col].dropna().iloc[0])
            if line_col and not grp_sorted[line_col].dropna().empty
            else "Primary Line"
        )

        # Machine-specific baselines per metric
        baselines = {
            m: _compute_baselines(working_metrics[m].loc[grp_sorted.index], m, working_metrics[m])
            for m in working_metrics
        }

        timeline_rows: list[dict[str, Any]] = []
        row_evals: list[dict[str, Any]] = []

        for orig_idx, row in grp_sorted.iterrows():
            ts_str = _format_ts_display(row[ts_col] if ts_col else None, row["_parsed_ts"], int(row["_source_row"]) - 1)
            readings: dict[str, Any] = {}
            deviations: list[dict[str, Any]] = []

            for m, series in working_metrics.items():
                val = series.loc[orig_idx]
                if pd.notna(val):
                    fval = float(val)
                    readings[m] = round(fval, 2)
                    dev = _evaluate_metric_deviation(m, fval, baselines[m], temp_unit=temp_unit)
                    if dev:
                        deviations.append(dev)

            # Check explicit failure flag column if provided
            explicit_fail = False
            if "failure_flag" in col_map:
                raw_f = str(row[col_map["failure_flag"]]).strip().lower()
                explicit_fail = raw_f in {"1", "true", "yes", "fail", "failure"}

            # Sort deviations by severity & z-score magnitude
            deviations.sort(key=lambda d: (sev_rank.get(d["severity"], 0), d["deviation_score"]), reverse=True)

            max_sev = "NORMAL"
            if deviations:
                max_sev = deviations[0]["severity"]
                if len(deviations) >= 3 and sev_rank[max_sev] < sev_rank["CRITICAL"]:
                    max_sev = "CRITICAL"
            elif explicit_fail:
                max_sev = "HIGH"
            elif bool(row["_iso_flag"]) and float(row["_iso_score"]) >= 0.65:
                max_sev = "LOW"

            row_status = status_from_sev[max_sev]
            timeline_entry = {
                "source_row": int(row["_source_row"]),
                "timestamp": ts_str,
                "parsed_ts": row["_parsed_ts"],
                "status": row_status,
                "severity": max_sev,
                "readings": readings,
                "deviations": deviations,
                "triggered_metrics": [d["label"] for d in deviations],
                "iso_flag": bool(row["_iso_flag"]),
                "ml_prob": round(float(row["_ml_prob"]), 4),
                "orig_idx": int(orig_idx),
            }
            timeline_rows.append(
                {
                    "source_row": timeline_entry["source_row"],
                    "timestamp": ts_str,
                    "status": row_status,
                    "severity": max_sev,
                    "readings": readings,
                    "triggered_metrics": timeline_entry["triggered_metrics"],
                }
            )
            row_evals.append(timeline_entry)

        # Compute state transitions along chronological timeline
        transitions: list[dict[str, str]] = []
        for idx_t in range(1, len(row_evals)):
            prev_st = row_evals[idx_t - 1]["status"]
            curr_st = row_evals[idx_t]["status"]
            if prev_st != curr_st:
                transitions.append(
                    {
                        "from": prev_st,
                        "to": curr_st,
                        "timestamp": row_evals[idx_t]["timestamp"],
                    }
                )

        # Identify contiguous abnormal episodes for exact First/Last Trigger Time tracking
        episodes: list[tuple[int, int]] = []
        ep_start: int | None = None
        for idx_r, ev in enumerate(row_evals):
            if ev["severity"] != "NORMAL":
                if ep_start is None:
                    ep_start = idx_r
            elif ep_start is not None:
                episodes.append((ep_start, idx_r - 1))
                ep_start = None
        if ep_start is not None:
            episodes.append((ep_start, len(row_evals) - 1))

        # Correlations on this machine across available numeric metrics for supporting evidence
        corr_evidence: list[str] = []
        if len(row_evals) >= 4 and len(num_metric_keys) >= 2:
            m_df = pd.DataFrame({k: working_metrics[k].loc[grp_sorted.index] for k in num_metric_keys}).dropna(axis=1, how="all")
            if m_df.shape[1] >= 2:
                corr = m_df.corr(numeric_only=True)
                cols_c = list(corr.columns)
                for a_i in range(len(cols_c)):
                    for b_i in range(a_i + 1, len(cols_c)):
                        val_c = corr.iloc[a_i, b_i]
                        if pd.notna(val_c) and abs(float(val_c)) >= 0.72:
                            la = METRIC_LABELS.get(cols_c[a_i], (cols_c[a_i], "", ""))[0]
                            lb = METRIC_LABELS.get(cols_c[b_i], (cols_c[b_i], "", ""))[0]
                            corr_evidence.append(f"{la} & {lb} move together (r = {float(val_c):.2f} across {len(m_df)} readings)")

        machine_peak_sev = "NORMAL"
        for s_idx, e_idx in episodes:
            ep_slice = row_evals[s_idx:e_idx + 1]
            first_ev = ep_slice[0]
            last_ev = ep_slice[-1]
            last_norm_ev = row_evals[s_idx - 1] if s_idx > 0 else None

            # Pick peak record in episode for worst severity & observed sensor values
            peak_ev = max(
                ep_slice,
                key=lambda x: (
                    sev_rank.get(x["severity"], 0),
                    x["deviations"][0]["deviation_score"] if x["deviations"] else 0.0,
                ),
            )
            ep_sev = peak_ev["severity"]
            if sev_rank[ep_sev] > sev_rank[machine_peak_sev]:
                machine_peak_sev = ep_sev

            # Collect unique contributing deviations (first_ev triggers first, then worst peak values)
            dev_by_metric: dict[str, dict[str, Any]] = {}
            for ev in ep_slice:
                for d in ev["deviations"]:
                    m = d["metric"]
                    prev_d = dev_by_metric.get(m)
                    if prev_d is None or (sev_rank[d["severity"]], d["deviation_score"]) > (sev_rank[prev_d["severity"]], prev_d["deviation_score"]):
                        dev_by_metric[m] = d

            ranked_devs = sorted(
                dev_by_metric.values(),
                key=lambda d: (sev_rank.get(d["severity"], 0), d["deviation_score"]),
                reverse=True,
            )

            if ranked_devs:
                primary_dev = ranked_devs[0]
                trigger_dev = first_ev["deviations"][0] if first_ev["deviations"] else primary_dev
                additional_devs = ranked_devs[1:]
                activity = _activity_name(primary_dev["metric"], primary_dev["direction"], len(ranked_devs))
                disruption_cat = _disruption_category(primary_dev["category"], len(ranked_devs))
            else:
                primary_dev = {
                    "metric": "isolation_forest",
                    "label": "Multivariate sensor pattern",
                    "category": "ml_failure_signal",
                    "observed_value": round(float(peak_ev["ml_prob"]) * 100.0, 1),
                    "unit": "% risk",
                    "baseline_range": "Normal operating cluster",
                    "severity": ep_sev,
                    "factor_text": "Unusual multi-sensor combination flagged by Isolation Forest / failure flag",
                }
                trigger_dev = primary_dev
                additional_devs = []
                activity = _activity_name("isolation_forest", "abnormal", 1)
                disruption_cat = "Multivariate Sensor Anomaly"

            onset_note = (
                f"First abnormal reading recorded at {first_ev['timestamp']}. "
                f"Transition occurred between last normal reading ({last_norm_ev['timestamp']}) and {first_ev['timestamp']}."
                if last_norm_ev
                else f"First abnormal observation recorded at dataset start ({first_ev['timestamp']}); onset may precede available records."
            )

            duration_str = _format_duration(first_ev["parsed_ts"], last_ev["parsed_ts"], len(ep_slice))

            # Build probable factors list in standard format for Recommendations engine
            prob_factors_std = [
                {
                    "category": d["category"],
                    "factor": d["factor_text"],
                    "observed_value": d["observed_value"],
                    "unit": d["unit"],
                    "severity": d["severity"],
                }
                for d in ranked_devs
            ] or [
                {
                    "category": "ml_failure_signal",
                    "factor": primary_dev["factor_text"],
                    "observed_value": primary_dev["observed_value"],
                    "unit": primary_dev["unit"],
                    "severity": ep_sev,
                }
            ]

            recs = generate_recommendations(
                entity_id=str(machine_id),
                risk_level=ep_sev,
                probable_factors=prob_factors_std,
                context={"rows_analyzed": len(ep_slice), "top_entity": str(machine_id)},
            )
            for r in recs:
                r["disclaimer"] = "Suggested Preventive Action (Not Confirmed Repair)"

            # Business impact estimate
            dt_hours = max(
                1.0 if ep_sev in {"HIGH", "CRITICAL"} else 0.5,
                float(peak_ev["readings"].get("downtime_minutes", 0.0)) / 60.0 + (2.5 if ep_sev == "CRITICAL" else 1.2),
            )
            def_rate = float(peak_ev["readings"].get("defect_rate_ppm", 2000.0)) / 1_000_000.0
            impact = estimate_business_impact(
                disruption_probability=0.85 if ep_sev == "CRITICAL" else (0.65 if ep_sev == "HIGH" else 0.40),
                estimated_downtime_hours=dt_hours,
                defect_rate=def_rate,
            )

            add_desc = "; ".join(d["factor_text"] for d in additional_devs[:3])
            simple_exp = (
                f"On {machine_id} ({line_val}), {activity.lower()} was first detected at {first_ev['timestamp']} "
                f"({trigger_dev['label']}: {trigger_dev['observed_value']} {trigger_dev['unit']} vs baseline {trigger_dev['baseline_range']}). "
                + (f"Other simultaneous signals: {add_desc}. " if add_desc else "")
                + "These observations indicate a likely contributing condition (correlation does not confirm physical root cause without inspection)."
            )

            shap_ev = (shap_by_row or {}).get(peak_ev["orig_idx"], [])
            supporting = [
                f"Source CSV row(s): {first_ev['source_row']} to {last_ev['source_row']} ({len(ep_slice)} reading(s))",
                f"Trigger reading at {first_ev['timestamp']}: {trigger_dev['label']} = {trigger_dev['observed_value']} {trigger_dev['unit']}",
                *corr_evidence[:2],
            ]
            if shap_ev:
                top_s = shap_ev[0]
                supporting.append(f"SHAP top ML feature: {top_s['feature']} (contribution {top_s['shap_contribution']:+.3f})")

            event_counter += 1
            events_out.append(
                {
                    "alert_id": f"ANM-{event_counter:03d}",
                    "dataset_id": dataset_id,
                    "machine_id": str(machine_id),
                    "production_line": line_val,
                    "abnormal_activity": activity,
                    "disruption_category": disruption_cat,
                    "severity": ep_sev,
                    "first_abnormal_timestamp": first_ev["timestamp"],
                    "last_abnormal_timestamp": last_ev["timestamp"],
                    "last_normal_timestamp": last_norm_ev["timestamp"] if last_norm_ev else None,
                    "detection_timestamp": detection_ts,
                    "onset_note": onset_note,
                    "duration": duration_str,
                    "triggering_metric": trigger_dev["label"],
                    "observed_value": f"{trigger_dev['observed_value']} {trigger_dev['unit']}".strip(),
                    "normal_baseline": trigger_dev["baseline_range"],
                    "major_contributing_factor": {
                        "label": f"Likely contributing factor: {primary_dev['factor_text']}",
                        "metric": primary_dev["label"],
                        "observed_value": f"{primary_dev['observed_value']} {primary_dev['unit']}".strip(),
                        "baseline": primary_dev["baseline_range"],
                        "distinction": "Model/Statistically Identified Probable Contributor",
                    },
                    "additional_contributing_factors": [
                        {
                            "label": d["factor_text"],
                            "metric": d["label"],
                            "observed_value": f"{d['observed_value']} {d['unit']}".strip(),
                            "baseline": d["baseline_range"],
                            "severity": d["severity"],
                        }
                        for d in additional_devs
                    ],
                    "confirmed_root_cause": "Unconfirmed — physical technician inspection required before confirming root cause.",
                    "supporting_evidence": supporting,
                    "sensor_readings_at_trigger": first_ev["readings"],
                    "sensor_readings_at_peak": peak_ev["readings"],
                    "normal_vs_abnormal": [
                        {
                            "metric": d["label"],
                            "normal_baseline": d["baseline_range"],
                            "observed_value": f"{d['observed_value']} {d['unit']}".strip(),
                            "severity": d["severity"],
                        }
                        for d in (ranked_devs if ranked_devs else [primary_dev])
                    ],
                    "simple_explanation": simple_exp,
                    "potential_operational_impact": impact,
                    "recommended_actions": recs,
                    "source_rows": [ev["source_row"] for ev in ep_slice],
                }
            )

        machine_timelines[str(machine_id)] = {
            "machine_id": str(machine_id),
            "production_line": line_val,
            "peak_severity": machine_peak_sev,
            "total_records": len(timeline_rows),
            "abnormal_records": sum(1 for t in timeline_rows if t["status"] != "Normal"),
            "transitions": transitions,
            "metrics_available": list(working_metrics.keys()),
            "baselines": {
                k: {"median": round(b["median"], 2), "q1": round(b["q1"], 2), "q3": round(b["q3"], 2)}
                for k, b in baselines.items()
            },
            "timeline": timeline_rows,
        }
        machine_summaries.append(
            {
                "machine_id": str(machine_id),
                "production_line": line_val,
                "status": "Normal" if machine_peak_sev == "NORMAL" else status_from_sev[machine_peak_sev],
                "peak_severity": machine_peak_sev,
                "total_records": len(timeline_rows),
                "abnormal_records": sum(1 for t in timeline_rows if t["status"] != "Normal"),
                "first_trigger_time": next((t["timestamp"] for t in timeline_rows if t["status"] != "Normal"), None),
                "transitions_count": len(transitions),
            }
        )

    events_out.sort(key=lambda e: (sev_rank.get(e["severity"], 0), len(e["source_rows"])), reverse=True)
    machines_normal = sum(1 for m in machine_summaries if m["peak_severity"] == "NORMAL")
    critical_cnt = sum(1 for e in events_out if e["severity"] == "CRITICAL")
    high_cnt = sum(1 for e in events_out if e["severity"] == "HIGH")

    return {
        "dataset_id": dataset_id,
        "dataset_name": dataset_name,
        "detection_timestamp": detection_ts,
        "column_mapping": col_map,
        "summary": {
            "total_records": int(len(df)),
            "machines_monitored": len(machine_summaries),
            "abnormal_events_detected": len(events_out),
            "critical_alerts": critical_cnt,
            "high_alerts": high_cnt,
            "machines_operating_normally": machines_normal,
            "machines_with_anomalies": len(machine_summaries) - machines_normal,
            "overall_status": (
                "HEALTHY"
                if len(events_out) == 0
                else ("CRITICAL" if critical_cnt > 0 else ("HIGH" if high_cnt > 0 else "WARNING"))
            ),
        },
        "anomaly_events": events_out,
        "machine_summaries": machine_summaries,
        "machine_timelines": machine_timelines,
    }
