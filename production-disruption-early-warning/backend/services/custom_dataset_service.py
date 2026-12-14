"""Dynamic custom CSV dataset ingestion, schema mapping, ML scoring, and intelligence analysis."""

from __future__ import annotations

import json
import re
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd

from backend.config import settings
from backend.services.data_loader import get_datastore
from src.data.inspect import detect_encoding_and_delimiter, inspect_csv
from src.intelligence.anomaly_timeline import analyze_dataset_anomalies
from src.intelligence.business_impact import estimate_business_impact
from src.intelligence.recommendations import generate_recommendations
from src.intelligence.risk_scoring import RiskInput, calculate_risk_profile
from src.intelligence.root_cause import analyze_root_causes, compute_shap_contributions

UPLOADS_DIR = settings.data_dir / "uploads"

COLUMN_ALIASES: dict[str, list[str]] = {
    "entity_id": [
        "machine_id", "machineid", "demo_asset_id", "line_id",
        "production_line_id", "asset_id", "equipment_id", "udi", "id",
    ],
    "production_line": [
        "production_line", "production_line_id", "line_id", "line", "cell_id",
    ],
    "timestamp": ["datetime", "timestamp", "shift_date", "date", "time", "recorded_at"],
    "volt": ["volt", "voltage", "avg_voltage"],
    "rotate": ["rotate", "rotational_speed", "rotational_speed_rpm", "rpm", "avg_rotation", "speed"],
    "pressure": ["pressure", "avg_pressure"],
    "vibration": ["vibration", "vibration_rms", "avg_vibration"],
    "air_temperature_k": ["air_temperature_k", "air_temperature", "ambient_temperature"],
    "process_temperature_k": [
        "process_temperature_k", "process_temperature", "machine_temperature",
        "avg_process_temperature_k", "temperature", "temp",
    ],
    "torque_nm": ["torque_nm", "torque", "avg_torque_nm"],
    "tool_wear_min": ["tool_wear_min", "tool_wear", "avg_tool_wear_min"],
    "oee_overall": ["oee_overall", "oee", "avg_oee"],
    "downtime_minutes": ["downtime_minutes", "downtime_unplanned_minutes", "total_downtime_minutes", "downtime"],
    "planned_quantity": ["planned_quantity", "planned_production_quantity", "avg_planned_quantity"],
    "actual_quantity": ["actual_quantity", "actual_production_quantity", "avg_actual_quantity", "production_quantity"],
    "defect_count": ["defect_count", "defective_units_produced", "total_defects", "defects"],
    "defect_rate_ppm": ["defect_rate_ppm"],
    "material_available_pct": ["material_available_pct", "avg_material_available_pct", "material_availability"],
    "planned_workforce": ["planned_workforce", "operator_headcount_planned"],
    "available_workforce": ["available_workforce", "operator_headcount_actual", "avg_available_workforce", "workforce_count"],
    "failure_flag": ["machine_failure", "failure_flag", "equipment_failure_flag", "disruption_flag", "failure"],
}


def _norm_col(name: str) -> str:
    s = name.strip().lower()
    s = re.sub(r"\[.*?\]", "", s)
    s = re.sub(r"[^a-z0-9]+", "_", s).strip("_")
    return s


def map_columns(columns: list[str]) -> dict[str, str]:
    """Return {canonical_field: original_column_name}."""
    norm_lookup = {_norm_col(c): c for c in columns}
    mapped: dict[str, str] = {}
    for canonical, aliases in COLUMN_ALIASES.items():
        for alias in aliases:
            if alias in norm_lookup:
                mapped[canonical] = norm_lookup[alias]
                break
    return mapped


def _safe_float(val: Any, default: float) -> float:
    try:
        if pd.isna(val):
            return default
        return float(val)
    except Exception:
        return default


def build_data_change_recommendations(
    df_raw: pd.DataFrame,
    df_clean: pd.DataFrame,
    inspection: dict[str, Any],
    col_map: dict[str, str],
) -> tuple[list[dict[str, Any]], list[str]]:
    """Inspect uploaded CSV and return actionable data changes needed + auto-cleaning actions performed."""
    changes: list[dict[str, Any]] = []
    auto_applied: list[str] = []

    dups = int(inspection.get("duplicate_rows", 0))
    if dups > 0:
        changes.append(
            {
                "severity": "REQUIRED",
                "column": "All Rows",
                "issue": f"{dups} duplicate row(s) found in your file.",
                "recommended_change": "Remove duplicate rows before export (already cleaned by our system).",
            }
        )
        auto_applied.append(f"Removed {dups} duplicate row(s).")

    for prof in inspection.get("column_profiles", []):
        col = prof["name"]
        miss_cnt = int(prof.get("missing_count", 0))
        miss_pct = float(prof.get("missing_pct", 0.0))
        out_cnt = int(prof.get("iqr_outliers", 0))
        inv_ts = int(prof.get("invalid_timestamps", 0))
        uniq = int(prof.get("unique_count", 0))

        if miss_cnt > 0:
            changes.append(
                {
                    "severity": "REQUIRED" if miss_pct >= 15.0 else "RECOMMENDED",
                    "column": col,
                    "issue": f"{miss_cnt} blank/missing values ({miss_pct}%).",
                    "recommended_change": (
                        f"Do not fill blanks with 0. Add a '{col}_missing' flag and fill using line median."
                        if miss_pct >= 15.0
                        else f"Fill missing '{col}' values using previous reading or median."
                    ),
                }
            )
        if inv_ts > 0:
            changes.append(
                {
                    "severity": "REQUIRED",
                    "column": col,
                    "issue": f"{inv_ts} wrong or unreadable date/time values.",
                    "recommended_change": f"Use standard date format (YYYY-MM-DD HH:MM:SS) in '{col}'.",
                }
            )
        if out_cnt > 0:
            changes.append(
                {
                    "severity": "RECOMMENDED",
                    "column": col,
                    "issue": f"{out_cnt} extreme/unusual value(s) detected (range {prof.get('min')} to {prof.get('max')}).",
                    "recommended_change": f"Check if '{col}' sensor had a spike or wrong unit; keep raw value with a flag.",
                }
            )
        if uniq <= 1 and len(df_raw) > 3:
            changes.append(
                {
                    "severity": "INFO",
                    "column": col,
                    "issue": f"All rows have the same value in '{col}' ({uniq} unique).",
                    "recommended_change": f"Remove '{col}' for ML training as a constant column adds no signal.",
                }
            )

    if "entity_id" not in col_map:
        changes.append(
            {
                "severity": "REQUIRED",
                "column": "machine_id / line_id",
                "issue": "No machine ID or line ID column found.",
                "recommended_change": "Add a 'machine_id' or 'production_line_id' column so each asset is tracked.",
            }
        )
    if "timestamp" not in col_map:
        changes.append(
            {
                "severity": "RECOMMENDED",
                "column": "datetime / timestamp",
                "issue": "No date/time column found.",
                "recommended_change": "Add a 'datetime' column to see trends and early warnings over time.",
            }
        )
    else:
        ts_col = col_map["timestamp"]
        parsed_raw = pd.to_datetime(df_raw[ts_col], errors="coerce").dropna()
        if not parsed_raw.is_monotonic_increasing and len(parsed_raw) > 1:
            changes.append(
                {
                    "severity": "RECOMMENDED",
                    "column": ts_col,
                    "issue": "Dates are not in order (oldest to newest).",
                    "recommended_change": f"Sort '{ts_col}' from oldest to newest (auto-sorted by our system).",
                }
            )
            auto_applied.append(f"Sorted rows by '{ts_col}' from oldest to newest.")

    if "process_temperature_k" in col_map:
        tcol = col_map["process_temperature_k"]
        tvals = pd.to_numeric(df_clean[tcol], errors="coerce").dropna()
        if not tvals.empty and float(tvals.median()) < 150.0:
            changes.append(
                {
                    "severity": "INFO",
                    "column": tcol,
                    "issue": f"Temperature looks like °C (median {tvals.median():.1f}°C) instead of Kelvin.",
                    "recommended_change": "Convert °C to Kelvin (+273.15) for ML models (auto-converted here).",
                }
            )
            auto_applied.append(f"Converted '{tcol}' from °C to Kelvin for scoring.")

    if "oee_overall" in col_map:
        ocol = col_map["oee_overall"]
        ovals = pd.to_numeric(df_clean[ocol], errors="coerce").dropna()
        if not ovals.empty and float(ovals.max()) > 1.5:
            changes.append(
                {
                    "severity": "INFO",
                    "column": ocol,
                    "issue": f"OEE is in 0-100% format (max {ovals.max():.1f}) instead of 0-1.",
                    "recommended_change": "Divide by 100 for standard 0-1 scale (auto-adjusted here).",
                }
            )
            auto_applied.append(f"Normalized '{ocol}' from % to 0-1 scale.")

    # Check impossible negative values in strictly non-negative operational columns
    non_neg_keys = [
        "volt", "rotate", "pressure", "vibration", "torque_nm", "tool_wear_min",
        "downtime_minutes", "planned_quantity", "actual_quantity", "defect_count",
        "material_available_pct", "planned_workforce", "available_workforce",
    ]
    for key in non_neg_keys:
        if key in col_map:
            cname = col_map[key]
            vals = pd.to_numeric(df_raw[cname], errors="coerce").dropna()
            neg_count = int((vals < 0).sum())
            if neg_count > 0:
                changes.append(
                    {
                        "severity": "REQUIRED",
                        "column": cname,
                        "issue": f"{neg_count} negative value(s) found (min {float(vals.min()):.2f}) in non-negative metric.",
                        "recommended_change": f"Correct negative sensor/count entries in '{cname}' before training or reporting.",
                    }
                )

    # Check duplicate (entity_id, timestamp) readings
    if "entity_id" in col_map and "timestamp" in col_map:
        ent_c, ts_c = col_map["entity_id"], col_map["timestamp"]
        key_dups = int(df_clean.duplicated(subset=[ent_c, ts_c]).sum())
        if key_dups > 0:
            changes.append(
                {
                    "severity": "RECOMMENDED",
                    "column": f"{ent_c} + {ts_c}",
                    "issue": f"{key_dups} conflicting reading(s) share the same machine and timestamp.",
                    "recommended_change": f"Aggregate or deduplicate matching ({ent_c}, {ts_c}) entries so trends stay accurate.",
                }
            )

    missing_ml_hints = []
    if not all(k in col_map for k in ["volt", "rotate", "pressure", "vibration"]) and not all(
        k in col_map for k in ["process_temperature_k", "rotate", "torque_nm", "tool_wear_min"]
    ):
        missing_ml_hints.append("volt, rotate, pressure, vibration (or torque_nm, tool_wear_min) for machine failure ML")
    if not any(k in col_map for k in ["material_available_pct", "available_workforce", "planned_workforce"]):
        missing_ml_hints.append("material_available_pct, available_workforce, planned_workforce for stock & shift alerts")
    if missing_ml_hints:
        changes.append(
            {
                "severity": "INFO",
                "column": "Optional Columns",
                "issue": "Some extra columns can unlock deeper AI checks.",
                "recommended_change": "Consider adding: " + "; ".join(missing_ml_hints),
            }
        )

    if not changes:
        changes.append(
            {
                "severity": "INFO",
                "column": "All Columns",
                "issue": "No missing values, no duplicates, and clean format.",
                "recommended_change": "Data is clean and ready for analysis.",
            }
        )

    if not auto_applied:
        auto_applied.append("Checked encoding, separator, duplicates, and kept raw data safe.")

    return changes, auto_applied


def analyze_uploaded_csv(
    file_path: Path,
    dataset_name: str,
    dataset_id: str,
    is_synthetic: bool = True,
) -> dict[str, Any]:
    UPLOADS_DIR.mkdir(parents=True, exist_ok=True)
    ds_dir = file_path.parent

    # 1. Inspect raw CSV using standard inspector
    inspection = inspect_csv(file_path, dataset_name)
    encoding = inspection["encoding"]
    delimiter = inspection["delimiter"].strip("'")
    df = pd.read_csv(file_path, encoding=encoding, sep=delimiter, low_memory=False)
    df_clean = df.drop_duplicates().reset_index(drop=True)

    col_map = map_columns(list(df_clean.columns))

    # Timestamp parsing if present
    ts_col = col_map.get("timestamp")
    if ts_col and ts_col in df_clean.columns:
        df_clean["_parsed_ts"] = pd.to_datetime(df_clean[ts_col], errors="coerce")
        df_clean = df_clean.sort_values("_parsed_ts", na_position="last").reset_index(drop=True)

    # Save cleaned CSV
    df_clean.drop(columns=["_parsed_ts"], errors="ignore").to_csv(ds_dir / "cleaned.csv", index=False)

    # 2. Detect available ML scoring mode
    ds_store = get_datastore()
    has_ai4i = all(k in col_map for k in ["process_temperature_k", "rotate", "torque_nm", "tool_wear_min"])
    has_pdm = all(k in col_map for k in ["volt", "rotate", "pressure", "vibration"])

    ml_mode = "heuristic_operational_rules"
    ml_probs = np.zeros(len(df_clean), dtype=float)
    anom_scores = np.zeros(len(df_clean), dtype=float)
    anom_flags = np.zeros(len(df_clean), dtype=bool)

    # Cap scoring batch to 5000 rows for instant interactive response while reporting full row counts
    eval_df = df_clean.head(5000).copy()
    shap_by_row: dict[int, list[dict[str, Any]]] = {}

    if has_ai4i and "machine_failure_ai4i" in ds_store.models:
        ml_mode = "XGBoost (AI4I Process Model)"
        art = ds_store.models["machine_failure_ai4i"]
        air_k = pd.to_numeric(eval_df[col_map["air_temperature_k"]], errors="coerce").fillna(300.0) if "air_temperature_k" in col_map else pd.Series(299.5, index=eval_df.index)
        proc_k = pd.to_numeric(eval_df[col_map["process_temperature_k"]], errors="coerce").fillna(310.0)
        # Convert Celsius to Kelvin automatically if median < 150
        if proc_k.median() < 150:
            proc_k = proc_k + 273.15
        if air_k.median() < 150:
            air_k = air_k + 273.15
        rpm = pd.to_numeric(eval_df[col_map["rotate"]], errors="coerce").fillna(1500.0).clip(lower=1.0)
        torque = pd.to_numeric(eval_df[col_map["torque_nm"]], errors="coerce").fillna(40.0)
        wear = pd.to_numeric(eval_df[col_map["tool_wear_min"]], errors="coerce").fillna(100.0)
        feats_df = pd.DataFrame({
            "air_temperature_k": air_k,
            "process_temperature_k": proc_k,
            "rotational_speed_rpm": rpm,
            "torque_nm": torque,
            "tool_wear_min": wear,
            "product_type_code": 1,
            "temp_diff_k": proc_k - air_k,
            "power_w": torque * rpm * (2.0 * np.pi / 60.0),
            "overstrain_index": torque * wear,
            "torque_speed_ratio": torque / rpm,
            "heat_dissipation_risk": (proc_k - air_k) * (1400.0 / rpm),
            "wear_power_interaction": wear * (torque * rpm * (2.0 * np.pi / 60.0)) / 1000.0,
        })
        X_mat = feats_df[art["features"]].to_numpy(dtype=np.float32)
        ml_probs = art["model"].predict_proba(X_mat)[:, 1]
        for ridx in np.argsort(-ml_probs)[:10]:
            if ml_probs[ridx] >= 0.30:
                shap_by_row[int(eval_df.index[ridx])] = compute_shap_contributions(art["model"], art["features"], X_mat[ridx], top_k=4)
    elif has_pdm and "machine_failure_microsoft" in ds_store.models:
        ml_mode = "RandomForest + IsolationForest (Telemetry Models)"
        art = ds_store.models["machine_failure_microsoft"]
        anom_art = ds_store.models["anomaly_detector"]
        volt = pd.to_numeric(eval_df[col_map["volt"]], errors="coerce").fillna(170.8)
        rotate = pd.to_numeric(eval_df[col_map["rotate"]], errors="coerce").fillna(446.6)
        press = pd.to_numeric(eval_df[col_map["pressure"]], errors="coerce").fillna(100.8)
        vib = pd.to_numeric(eval_df[col_map["vibration"]], errors="coerce").fillna(40.4)

        fdict = {
            "volt": volt, "rotate": rotate, "pressure": press, "vibration": vib,
            "volt_mean_6h": volt, "volt_std_6h": 3.5, "volt_mean_24h": volt, "volt_std_24h": 3.5, "volt_delta_24h": volt - 170.8,
            "rotate_mean_6h": rotate, "rotate_std_6h": 15.0, "rotate_mean_24h": rotate, "rotate_std_24h": 15.0, "rotate_delta_24h": rotate - 446.6,
            "pressure_mean_6h": press, "pressure_std_6h": 4.0, "pressure_mean_24h": press, "pressure_std_24h": 4.0, "pressure_delta_24h": press - 100.8,
            "vibration_mean_6h": vib, "vibration_std_6h": 3.0, "vibration_mean_24h": vib, "vibration_std_24h": 3.0, "vibration_delta_24h": vib - 40.4,
            "error_count_24h": 0.0, "error_count_48h": 0.0, "hours_since_last_maint": 200.0, "age": 8.0, "model_code": 2,
        }
        X_df = pd.DataFrame({k: fdict[k] for k in art["features"]})
        X_mat = X_df.to_numpy(dtype=np.float32)
        ml_probs = art["model"].predict_proba(X_mat)[:, 1]
        for ridx in np.argsort(-ml_probs)[:10]:
            if ml_probs[ridx] >= 0.25:
                shap_by_row[int(eval_df.index[ridx])] = compute_shap_contributions(art["model"], art["features"], X_mat[ridx], top_k=4)

        X_anom = pd.DataFrame({k: fdict[k] for k in anom_art["features"]}).to_numpy(dtype=np.float32)
        X_scaled = anom_art["scaler"].transform(X_anom)
        raw_anom = -anom_art["model"].decision_function(X_scaled)
        anom_scores = np.clip((raw_anom + 0.15) / 0.35, 0.0, 1.0)
        anom_flags = (anom_art["model"].predict(X_scaled) == -1) | (np.max(np.abs(X_scaled), axis=1) > 3.0)

    # 3. Row-level Risk, Root Cause & Business Impact evaluation
    scored_rows: list[dict[str, Any]] = []
    worst_factor_by_cat: dict[str, dict[str, Any]] = {}
    entities_by_cat: dict[str, list[str]] = {}
    row_counts_by_cat: dict[str, int] = {}
    risk_counts = {"LOW": 0, "MEDIUM": 0, "HIGH": 0, "CRITICAL": 0}
    sev_rank = {"CRITICAL": 3, "HIGH": 2, "MEDIUM": 1, "LOW": 0}

    for i, row in eval_df.iterrows():
        ent_id = str(row[col_map["entity_id"]]) if "entity_id" in col_map else f"ROW-{i+1:04d}"
        ts_val = str(row[ts_col]) if ts_col and ts_col in eval_df.columns else f"Rec #{i+1}"

        vib_v = _safe_float(row[col_map["vibration"]], 40.0) if "vibration" in col_map else None
        temp_v = _safe_float(row[col_map["process_temperature_k"]], 310.0) if "process_temperature_k" in col_map else None
        if temp_v is not None and temp_v < 150.0:
            temp_v += 273.15
        volt_v = _safe_float(row[col_map["volt"]], 170.0) if "volt" in col_map else None
        press_v = _safe_float(row[col_map["pressure"]], 100.0) if "pressure" in col_map else None
        torque_v = _safe_float(row[col_map["torque_nm"]], 40.0) if "torque_nm" in col_map else None
        wear_v = _safe_float(row[col_map["tool_wear_min"]], 80.0) if "tool_wear_min" in col_map else None

        mat_raw = _safe_float(row[col_map["material_available_pct"]], 100.0) if "material_available_pct" in col_map else 100.0
        mat_ratio = mat_raw / 100.0 if mat_raw > 1.5 else mat_raw

        if "available_workforce" in col_map and "planned_workforce" in col_map:
            wf_ratio = _safe_float(row[col_map["available_workforce"]], 10.0) / max(1.0, _safe_float(row[col_map["planned_workforce"]], 10.0))
        else:
            wf_ratio = 1.0

        oee_v = _safe_float(row[col_map["oee_overall"]], 0.78) if "oee_overall" in col_map else 0.78
        if oee_v > 1.5:
            oee_v /= 100.0

        dt_min = _safe_float(row[col_map["downtime_minutes"]], 0.0) if "downtime_minutes" in col_map else 0.0
        if "defect_rate_ppm" in col_map:
            defect_ppm = _safe_float(row[col_map["defect_rate_ppm"]], 2000.0)
            has_defect_col = True
        elif "defect_count" in col_map and "actual_quantity" in col_map:
            dcnt = _safe_float(row[col_map["defect_count"]], 0.0)
            aqty = max(1.0, _safe_float(row[col_map["actual_quantity"]], 100.0))
            defect_ppm = (dcnt / aqty) * 1_000_000.0
            has_defect_col = True
        else:
            defect_ppm = 2000.0
            has_defect_col = False

        prob = float(ml_probs[i]) if (has_ai4i or has_pdm) else min(
            0.95,
            0.10
            + (0.35 if dt_min > 40 else 0.0)
            + (0.25 if mat_ratio < 0.75 else 0.0)
            + (0.20 if wf_ratio < 0.8 else 0.0)
            + (0.25 if oee_v < 0.60 else 0.0),
        )
        if "failure_flag" in col_map and str(row[col_map["failure_flag"]]).strip().lower() in {"1", "true", "yes"}:
            prob = max(prob, 0.85)

        health = max(15.0, min(99.0, 100.0 - prob * 55.0 - float(anom_scores[i]) * 25.0 - (dt_min / 6.0)))
        risk = calculate_risk_profile(
            RiskInput(
                ml_failure_probability=prob,
                ml_disruption_probability=prob,
                anomaly_score_norm=float(anom_scores[i]),
                machine_health_index=health,
                oee_overall=oee_v,
                defect_rate_ppm=defect_ppm,
                material_availability_ratio=min(1.2, mat_ratio),
                workforce_availability_ratio=min(1.1, wf_ratio),
                delivery_urgency_score=0.55 if dt_min > 30 else 0.25,
            )
        )
        risk_counts[risk["risk_level"]] += 1

        rc = analyze_root_causes(
            ent_id,
            {
                "vibration": vib_v,
                "process_temperature_k": temp_v,
                "volt": volt_v,
                "pressure": press_v,
                "torque_nm": torque_v,
                "tool_wear_min": wear_v,
                "downtime_minutes": dt_min if "downtime_minutes" in col_map else None,
                "material_availability_ratio": mat_ratio if "material_available_pct" in col_map else None,
                "workforce_availability_ratio": wf_ratio if "available_workforce" in col_map else None,
                "defect_rate_ppm": defect_ppm if has_defect_col else None,
                "oee_overall": oee_v if "oee_overall" in col_map else None,
                "ml_probability": prob,
            },
        )
        for fac in rc["probable_contributing_factors"]:
            cat = fac["category"]
            row_counts_by_cat[cat] = row_counts_by_cat.get(cat, 0) + 1
            ents = entities_by_cat.setdefault(cat, [])
            if ent_id not in ents:
                ents.append(ent_id)
            prev = worst_factor_by_cat.get(cat)
            if prev is None:
                worst_factor_by_cat[cat] = fac
            else:
                curr_score = (sev_rank.get(fac.get("severity", "LOW"), 0), abs(float(fac.get("observed_value") or 0.0)))
                prev_score = (sev_rank.get(prev.get("severity", "LOW"), 0), abs(float(prev.get("observed_value") or 0.0)))
                # For "lower is worse" ratios (material/workforce/oee), smaller observed_value is worse
                if cat in {"material_shortage", "workforce_shortage", "production_efficiency"}:
                    if curr_score[0] > prev_score[0] or (curr_score[0] == prev_score[0] and curr_score[1] < prev_score[1]):
                        worst_factor_by_cat[cat] = fac
                elif curr_score > prev_score:
                    worst_factor_by_cat[cat] = fac

        impact = estimate_business_impact(
            disruption_probability=prob,
            estimated_downtime_hours=max(0.5, dt_min / 60.0 + prob * 4.0),
            defect_rate=defect_ppm / 1_000_000.0,
        )

        scored_rows.append(
            {
                "row_index": i + 1,
                "entity_id": ent_id,
                "timestamp": ts_val,
                "ml_probability": round(prob, 4),
                "anomaly_flag": bool(anom_flags[i]),
                "risk_score": risk["operational_risk_score"],
                "risk_level": risk["risk_level"],
                "estimated_impact_usd": impact["total_estimated_financial_impact_usd"],
                "top_driver": rc["probable_contributing_factors"][0]["factor"] if rc["probable_contributing_factors"] else "Nominal operating range",
                "raw_preview": {str(k): (None if pd.isna(v) else (float(v) if isinstance(v, (int, float, np.number)) else str(v))) for k, v in list(row.items())[:8]},
            }
        )

    # Sort top risky records
    top_risk_rows = sorted(scored_rows, key=lambda r: (r["risk_score"], r["ml_probability"]), reverse=True)[:50]
    overall_risk = round(float(np.mean([r["risk_score"] for r in scored_rows])) if scored_rows else 0.0, 2)
    peak_risk = round(float(np.max([r["risk_score"] for r in scored_rows])) if scored_rows else 0.0, 2)
    total_est_impact = round(sum(r["estimated_impact_usd"] for r in top_risk_rows[:10]), 2)

    top_factors = sorted(
        worst_factor_by_cat.values(),
        key=lambda f: (sev_rank.get(f.get("severity", "LOW"), 0), row_counts_by_cat.get(f["category"], 0)),
        reverse=True,
    )[:8]
    peak_level = "CRITICAL" if peak_risk >= 80 else ("HIGH" if peak_risk >= 60 else ("MEDIUM" if peak_risk >= 30 else "LOW"))
    avg_dt = round(float(pd.to_numeric(eval_df[col_map["downtime_minutes"]], errors="coerce").mean()), 1) if "downtime_minutes" in col_map else None
    rec_context = {
        "rows_analyzed": len(scored_rows),
        "peak_risk_score": peak_risk,
        "top_entity": top_risk_rows[0]["entity_id"] if top_risk_rows else dataset_name,
        "affected_entities_by_cat": entities_by_cat,
        "row_counts_by_cat": row_counts_by_cat,
        "avg_downtime_min": avg_dt,
    }
    recommendations = generate_recommendations(dataset_name, peak_level, top_factors, context=rec_context)

    # Build numeric series chart data (first 60 records, up to 3 numeric columns + risk_score)
    numeric_cols = [c for c in df_clean.columns if pd.api.types.is_numeric_dtype(df_clean[c]) and c != "_parsed_ts"][:3]
    chart_series = []
    for idx, r in enumerate(scored_rows[:60]):
        pt: dict[str, Any] = {"label": r["timestamp"][:16], "risk_score": r["risk_score"]}
        for nc in numeric_cols:
            val = eval_df.iloc[idx][nc]
            pt[nc] = round(float(val), 2) if pd.notna(val) else 0.0
        chart_series.append(pt)

    data_changes_needed, data_cleaning_summary = build_data_change_recommendations(
        df_raw=df,
        df_clean=df_clean,
        inspection=inspection,
        col_map=col_map,
    )

    plain_summary = [
        f"Checked {len(scored_rows)} rows and {inspection['column_count']} columns using {ml_mode}.",
        f"Highest risk found: {peak_risk}/100 ({peak_level}); {risk_counts['HIGH'] + risk_counts['CRITICAL']} high-risk row(s) and {int(sum(1 for r in scored_rows if r['anomaly_flag']))} sensor anomaly row(s).",
        f"Top issue to fix first: {top_risk_rows[0]['entity_id']} ({top_risk_rows[0]['top_driver']})" if top_risk_rows else "All rows are within normal limits.",
    ]

    # 4. Run chronological anomaly & trigger-time engine on raw chronological records
    anomaly_report = analyze_dataset_anomalies(
        df_raw=df_clean.drop(columns=["_parsed_ts"], errors="ignore").head(5000),
        dataset_name=dataset_name,
        dataset_id=dataset_id,
        ml_probs=ml_probs,
        shap_by_row=shap_by_row,
    )

    result = {
        "engine_version": 3,
        "dataset_id": dataset_id,
        "dataset_name": dataset_name,
        "uploaded_at": datetime.now(timezone.utc).isoformat(),
        "is_synthetic": is_synthetic,
        "ml_scoring_engine": ml_mode,
        "plain_summary": plain_summary,
        "inspection": {
            "row_count": inspection["row_count"],
            "column_count": inspection["column_count"],
            "encoding": inspection["encoding"],
            "delimiter": inspection["delimiter"],
            "duplicate_rows": inspection["duplicate_rows"],
            "total_missing_cells": inspection["total_missing_cells"],
            "iqr_outliers_total": inspection["iqr_outliers_total"],
            "column_profiles": inspection["column_profiles"],
        },
        "canonical_mapping": col_map,
        "data_changes_needed": data_changes_needed,
        "data_cleaning_summary": data_cleaning_summary,
        "summary": {
            "rows_analyzed": len(scored_rows),
            "average_risk_score": overall_risk,
            "peak_risk_score": peak_risk,
            "peak_risk_level": peak_level,
            "high_or_critical_count": risk_counts["HIGH"] + risk_counts["CRITICAL"],
            "anomalies_detected": int(sum(1 for r in scored_rows if r["anomaly_flag"])),
            "top_10_estimated_impact_usd": total_est_impact,
        },
        "risk_distribution": [
            {"level": k, "count": v} for k, v in risk_counts.items()
        ],
        "chart_numeric_columns": numeric_cols,
        "chart_series": chart_series,
        "top_risk_records": top_risk_rows,
        "probable_contributing_factors": top_factors,
        "recommendations": recommendations,
        "anomaly_report": anomaly_report,
    }
    (ds_dir / "analysis.json").write_text(json.dumps(result, indent=2, default=str), encoding="utf-8")
    return result


def save_and_analyze_upload(filename: str, content: bytes, dataset_name: str | None = None, is_synthetic: bool = True) -> dict[str, Any]:
    if not filename.lower().endswith(".csv"):
        raise ValueError("Only .csv files are supported for dataset upload.")
    if not content or len(content) == 0:
        raise ValueError("Uploaded CSV file is empty.")

    slug = re.sub(r"[^a-zA-Z0-9_-]+", "_", Path(filename).stem).strip("_")[:32] or "dataset"
    ds_id = f"{slug}_{uuid.uuid4().hex[:6]}"
    ds_dir = UPLOADS_DIR / ds_id
    ds_dir.mkdir(parents=True, exist_ok=True)
    raw_path = ds_dir / "raw.csv"
    raw_path.write_bytes(content)

    display_name = (dataset_name or Path(filename).stem).strip()
    return analyze_uploaded_csv(raw_path, dataset_name=display_name, dataset_id=ds_id, is_synthetic=is_synthetic)


def list_uploaded_datasets() -> list[dict[str, Any]]:
    if not UPLOADS_DIR.exists():
        return []
    items = []
    for ds_dir in sorted(UPLOADS_DIR.iterdir(), key=lambda p: p.stat().st_mtime, reverse=True):
        meta_path = ds_dir / "analysis.json"
        if ds_dir.is_dir() and meta_path.exists():
            data = json.loads(meta_path.read_text(encoding="utf-8"))
            items.append(
                {
                    "dataset_id": data["dataset_id"],
                    "dataset_name": data["dataset_name"],
                    "uploaded_at": data["uploaded_at"],
                    "is_synthetic": data.get("is_synthetic", True),
                    "ml_scoring_engine": data["ml_scoring_engine"],
                    "row_count": data["inspection"]["row_count"],
                    "column_count": data["inspection"]["column_count"],
                    "peak_risk_level": data["summary"]["peak_risk_level"],
                    "average_risk_score": data["summary"]["average_risk_score"],
                }
            )
    return items


def get_uploaded_dataset_analysis(dataset_id: str) -> dict[str, Any] | None:
    safe_id = re.sub(r"[^a-zA-Z0-9_-]", "", dataset_id)
    ds_dir = UPLOADS_DIR / safe_id
    meta_path = ds_dir / "analysis.json"
    if not meta_path.exists():
        return None
    data = json.loads(meta_path.read_text(encoding="utf-8"))
    raw_path = ds_dir / "raw.csv"
    if data.get("engine_version", 1) < 3 and raw_path.exists():
        return analyze_uploaded_csv(
            raw_path,
            dataset_name=data.get("dataset_name", safe_id),
            dataset_id=safe_id,
            is_synthetic=data.get("is_synthetic", True),
        )
    return data


def get_anomaly_report(dataset_id: str | None = None) -> dict[str, Any]:
    """Return full chronological anomaly & root cause report for an uploaded or built-in dataset."""
    if dataset_id == "builtin_demo_dataset":
        demo_path = settings.data_dir / "reports" / "demo_pipeline" / "demo_unified_manufacturing_dataset.csv"
        if demo_path.exists():
            df_demo = pd.read_csv(demo_path)
            return analyze_dataset_anomalies(df_demo, "Demo Manufacturing Dataset (DEMO-M01..M06)", "builtin_demo_dataset")

    if dataset_id and dataset_id != "builtin_plant_telemetry":
        analysis = get_uploaded_dataset_analysis(dataset_id)
        if analysis and "anomaly_report" in analysis:
            return analysis["anomaly_report"]

    # If latest uploaded dataset exists and no built-in explicitly requested, default to newest upload or plant telemetry
    if not dataset_id:
        uploads = list_uploaded_datasets()
        if uploads:
            latest = get_uploaded_dataset_analysis(uploads[0]["dataset_id"])
            if latest and "anomaly_report" in latest:
                return latest["anomaly_report"]

    # Fallback: analyze built-in plant recent telemetry from Microsoft PdM + operational slice
    ds = get_datastore()
    recent = ds.ms_telemetry.sort_values("datetime").groupby("machineID", sort=True).tail(24).reset_index(drop=True)
    return analyze_dataset_anomalies(recent, "Plant Machine Telemetry (Latest 24h Window)", "builtin_plant_telemetry")


def delete_uploaded_dataset(dataset_id: str) -> bool:
    safe_id = re.sub(r"[^a-zA-Z0-9_-]", "", dataset_id)
    ds_dir = UPLOADS_DIR / safe_id
    if not ds_dir.exists() or not ds_dir.is_dir():
        return False
    for child in ds_dir.iterdir():
        child.unlink()
    ds_dir.rmdir()
    return True
