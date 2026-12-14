"""End-to-end ingestion, schema validation, preprocessing, crosswalk, and insight pipeline for production_disruption_demo_dataset."""

from __future__ import annotations

import json
import logging
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd

from src.intelligence.business_impact import estimate_business_impact
from src.intelligence.recommendations import generate_recommendations
from src.intelligence.risk_scoring import RiskInput, calculate_risk_profile
from src.intelligence.root_cause import analyze_root_causes

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
)
logger = logging.getLogger(__name__)

PROJECT_ROOT = Path(__file__).resolve().parents[2]
DEMO_DATASET_DIR = PROJECT_ROOT.parent / "production_disruption_demo_dataset"
DEMO_OUT_DIR = PROJECT_ROOT / "data" / "reports" / "demo_pipeline"
DEMO_CLEAN_DIR = DEMO_OUT_DIR / "cleaned"

EXPECTED_DEMO_FILES = {
    "mfg005": DEMO_DATASET_DIR / "mfg005_sample" / "mfg005_line_performance_sample.csv",
    "pdm_machines": DEMO_DATASET_DIR / "microsoft_pdm_sample" / "PdM_machines_sample.csv",
    "pdm_telemetry": DEMO_DATASET_DIR / "microsoft_pdm_sample" / "PdM_telemetry_sample.csv",
    "pdm_errors": DEMO_DATASET_DIR / "microsoft_pdm_sample" / "PdM_errors_sample.csv",
    "pdm_failures": DEMO_DATASET_DIR / "microsoft_pdm_sample" / "PdM_failures_sample.csv",
    "pdm_maint": DEMO_DATASET_DIR / "microsoft_pdm_sample" / "PdM_maint_sample.csv",
    "ai4i": DEMO_DATASET_DIR / "ai4i_sample" / "ai4i_2020_style_sample.csv",
    "crosswalk": DEMO_DATASET_DIR / "integration_demo" / "demo_asset_crosswalk.csv",
    "unified_reference": DEMO_DATASET_DIR / "integration_demo" / "unified_demo_dataset.csv",
}

EXPECTED_SCHEMAS = {
    "mfg005": [
        "event_id", "timestamp", "plant_id", "production_line_id", "machine_id",
        "planned_quantity", "actual_quantity", "downtime_minutes", "defect_count",
        "scrap_quantity", "planned_workforce", "available_workforce",
        "material_available_pct", "source_dataset", "is_synthetic",
    ],
    "pdm_machines": ["machine_id", "model", "age_years", "source_dataset", "is_synthetic"],
    "pdm_telemetry": ["datetime", "machine_id", "volt", "rotate", "pressure", "vibration", "source_dataset", "is_synthetic"],
    "pdm_errors": ["datetime", "machine_id", "errorID", "source_dataset", "is_synthetic"],
    "pdm_failures": ["datetime", "machine_id", "failure", "source_dataset", "is_synthetic"],
    "pdm_maint": ["datetime", "machine_id", "comp", "source_dataset", "is_synthetic"],
    "ai4i": [
        "demo_record_id", "demo_asset_id", "Type", "Air_temperature_K", "Process_temperature_K",
        "Rotational_speed_rpm", "Torque_Nm", "Tool_wear_min", "Machine_failure",
        "TWF", "HDF", "PWF", "OSF", "RNF", "source_dataset", "is_synthetic",
    ],
    "crosswalk": [
        "demo_asset_id", "mfg005_machine_id", "microsoft_pdm_machine_id",
        "ai4i_demo_asset_id", "mapping_type", "is_synthetic",
    ],
    "unified_reference": [
        "demo_asset_id", "production_events", "avg_planned_quantity", "avg_actual_quantity",
        "total_downtime_minutes", "total_defects", "avg_available_workforce",
        "avg_material_available_pct", "avg_voltage", "avg_rotation", "avg_pressure",
        "avg_vibration", "avg_process_temperature_K", "avg_torque_Nm", "avg_tool_wear_min",
        "ai4i_demo_failure_count", "pdm_demo_failure_count", "source_dataset", "is_synthetic",
    ],
}


def load_all_demo_csvs() -> dict[str, pd.DataFrame]:
    """Task 1: Load all 9 CSV files from production_disruption_demo_dataset."""
    loaded: dict[str, pd.DataFrame] = {}
    for key, path in EXPECTED_DEMO_FILES.items():
        if not path.exists():
            raise FileNotFoundError(f"Demo dataset file missing: {path}")
        loaded[key] = pd.read_csv(path)
    return loaded


def inspect_and_validate_schemas(tables: dict[str, pd.DataFrame]) -> list[dict[str, Any]]:
    """Task 2: Inspect and validate schemas, missingness, duplicates, timestamps, and synthetic flags."""
    reports: list[dict[str, Any]] = []
    for key, df in tables.items():
        expected_cols = EXPECTED_SCHEMAS[key]
        missing_cols = [c for c in expected_cols if c not in df.columns]
        dup_count = int(df.duplicated().sum())
        missing_cells = int(df.isna().sum().sum())
        is_all_synthetic = bool("is_synthetic" in df.columns and df["is_synthetic"].astype(bool).all())

        ts_col = "timestamp" if "timestamp" in df.columns else ("datetime" if "datetime" in df.columns else None)
        invalid_ts = 0
        if ts_col:
            parsed = pd.to_datetime(df[ts_col], errors="coerce")
            invalid_ts = int(parsed.isna().sum())

        reports.append(
            {
                "table_key": key,
                "file_name": EXPECTED_DEMO_FILES[key].name,
                "row_count": int(len(df)),
                "column_count": int(len(df.columns)),
                "schema_valid": len(missing_cols) == 0,
                "missing_columns": missing_cols,
                "duplicate_rows": dup_count,
                "missing_cells": missing_cells,
                "invalid_timestamps": invalid_ts,
                "all_records_synthetic": is_all_synthetic,
                "columns": list(df.columns),
            }
        )
    return reports


def preprocess_demo_tables(tables: dict[str, pd.DataFrame]) -> dict[str, pd.DataFrame]:
    """Task 3: Clean, parse timestamps, sort chronologically, standardize strings, and flag IQR outliers."""
    DEMO_CLEAN_DIR.mkdir(parents=True, exist_ok=True)
    cleaned: dict[str, pd.DataFrame] = {}

    for key, raw_df in tables.items():
        df = raw_df.copy().drop_duplicates().reset_index(drop=True)
        if "timestamp" in df.columns:
            df["timestamp_raw"] = df["timestamp"].astype(str)
            df["timestamp"] = pd.to_datetime(df["timestamp"], errors="coerce")
            df = df.dropna(subset=["timestamp"]).sort_values(["timestamp", "machine_id"]).reset_index(drop=True)
        elif "datetime" in df.columns:
            df["datetime_raw"] = df["datetime"].astype(str)
            df["datetime"] = pd.to_datetime(df["datetime"], errors="coerce")
            df = df.dropna(subset=["datetime"]).sort_values(["machine_id", "datetime"]).reset_index(drop=True)

        if key == "pdm_telemetry":
            for col in ["volt", "rotate", "pressure", "vibration"]:
                q1, q3 = df[col].quantile(0.25), df[col].quantile(0.75)
                iqr = q3 - q1
                if iqr > 0:
                    df[f"{col}_outlier_flag"] = ((df[col] < q1 - 1.5 * iqr) | (df[col] > q3 + 1.5 * iqr)).astype(int)
                else:
                    df[f"{col}_outlier_flag"] = 0

        if key == "mfg005":
            df["efficiency_pct"] = (df["actual_quantity"] / df["planned_quantity"].clip(lower=1) * 100.0).round(2)
            df["workforce_ratio_pct"] = (df["available_workforce"] / df["planned_workforce"].clip(lower=1) * 100.0).round(2)

        if key == "ai4i":
            df["temp_diff_k"] = (df["Process_temperature_K"] - df["Air_temperature_K"]).round(2)

        df.to_csv(DEMO_CLEAN_DIR / f"{key}_cleaned.csv", index=False)
        cleaned[key] = df

    return cleaned


def test_crosswalk_mapping(cleaned: dict[str, pd.DataFrame]) -> dict[str, Any]:
    """Task 4: Verify synthetic cross-source identifier mapping in demo_asset_crosswalk.csv."""
    cw = cleaned["crosswalk"]
    mfg_ids = set(cleaned["mfg005"]["machine_id"].unique())
    pdm_ids = set(cleaned["pdm_machines"]["machine_id"].unique())
    ai4i_ids = set(cleaned["ai4i"]["demo_asset_id"].unique())

    checks = {
        "row_count_matches_6_assets": len(cw) == 6,
        "all_explicitly_synthetic": bool(cw["is_synthetic"].astype(bool).all()),
        "mapping_type_is_synthetic_crosswalk": bool((cw["mapping_type"] == "SYNTHETIC_DEMO_CROSSWALK").all()),
        "mfg005_ids_matched_100pct": set(cw["mfg005_machine_id"]).issubset(mfg_ids),
        "pdm_ids_matched_100pct": set(cw["microsoft_pdm_machine_id"]).issubset(pdm_ids),
        "ai4i_ids_matched_100pct": set(cw["ai4i_demo_asset_id"]).issubset(ai4i_ids),
    }
    return {
        "all_passed": all(checks.values()),
        "checks": checks,
        "crosswalk_rows": cw.to_dict(orient="records"),
    }


def generate_and_compare_unified(cleaned: dict[str, pd.DataFrame]) -> dict[str, Any]:
    """Task 5: Independently build unified demo dataset via crosswalk and compare with unified_demo_dataset.csv."""
    cw = cleaned["crosswalk"]
    mfg = cleaned["mfg005"].merge(
        cw[["demo_asset_id", "mfg005_machine_id"]], left_on="machine_id", right_on="mfg005_machine_id", how="inner"
    )
    telem = cleaned["pdm_telemetry"].merge(
        cw[["demo_asset_id", "microsoft_pdm_machine_id"]], left_on="machine_id", right_on="microsoft_pdm_machine_id", how="inner"
    )
    failures = cleaned["pdm_failures"].merge(
        cw[["demo_asset_id", "microsoft_pdm_machine_id"]], left_on="machine_id", right_on="microsoft_pdm_machine_id", how="inner"
    )
    ai4i = cleaned["ai4i"].merge(
        cw[["demo_asset_id", "ai4i_demo_asset_id"]], on="demo_asset_id", how="inner"
    )

    mfg_agg = (
        mfg.groupby("demo_asset_id")
        .agg(
            production_events=("event_id", "count"),
            avg_planned_quantity=("planned_quantity", "mean"),
            avg_actual_quantity=("actual_quantity", "mean"),
            total_downtime_minutes=("downtime_minutes", "sum"),
            total_defects=("defect_count", "sum"),
            avg_available_workforce=("available_workforce", "mean"),
            avg_material_available_pct=("material_available_pct", "mean"),
        )
        .reset_index()
    )
    telem_agg = (
        telem.groupby("demo_asset_id")
        .agg(
            avg_voltage=("volt", "mean"),
            avg_rotation=("rotate", "mean"),
            avg_pressure=("pressure", "mean"),
            avg_vibration=("vibration", "mean"),
        )
        .reset_index()
    )
    ai4i_agg = (
        ai4i.groupby("demo_asset_id")
        .agg(
            avg_process_temperature_K=("Process_temperature_K", "mean"),
            avg_torque_Nm=("Torque_Nm", "mean"),
            avg_tool_wear_min=("Tool_wear_min", "mean"),
            ai4i_demo_failure_count=("Machine_failure", "sum"),
        )
        .reset_index()
    )
    pdm_fail_agg = (
        failures.groupby("demo_asset_id")
        .size()
        .reset_index(name="pdm_demo_failure_count")
    )

    gen = (
        cw[["demo_asset_id"]]
        .merge(mfg_agg, on="demo_asset_id", how="left")
        .merge(telem_agg, on="demo_asset_id", how="left")
        .merge(ai4i_agg, on="demo_asset_id", how="left")
        .merge(pdm_fail_agg, on="demo_asset_id", how="left")
    )
    gen["pdm_demo_failure_count"] = gen["pdm_demo_failure_count"].fillna(0).astype(int)
    gen["source_dataset"] = "SYNTHETIC_MULTI_SOURCE_DEMO"
    gen["is_synthetic"] = True
    gen = gen.sort_values("demo_asset_id").reset_index(drop=True)

    DEMO_OUT_DIR.mkdir(parents=True, exist_ok=True)
    gen.to_csv(DEMO_OUT_DIR / "demo_unified_generated.csv", index=False)

    ref = cleaned["unified_reference"].sort_values("demo_asset_id").reset_index(drop=True)
    numeric_cols = [
        "production_events", "avg_planned_quantity", "avg_actual_quantity", "total_downtime_minutes",
        "total_defects", "avg_available_workforce", "avg_material_available_pct", "avg_voltage",
        "avg_rotation", "avg_pressure", "avg_vibration", "avg_process_temperature_K",
        "avg_torque_Nm", "avg_tool_wear_min", "ai4i_demo_failure_count", "pdm_demo_failure_count",
    ]
    col_diffs: dict[str, float] = {}
    for col in numeric_cols:
        max_diff = float(np.max(np.abs(gen[col].astype(float) - ref[col].astype(float))))
        col_diffs[col] = round(max_diff, 8)

    exact_match = all(v < 1e-6 for v in col_diffs.values()) and list(gen.columns) == list(ref.columns)
    return {
        "exact_match": exact_match,
        "generated_rows": int(len(gen)),
        "reference_rows": int(len(ref)),
        "max_column_abs_diff": col_diffs,
        "generated_records": gen.to_dict(orient="records"),
    }


def compute_machine_insights_and_scenarios(cleaned: dict[str, pd.DataFrame], unified_records: list[dict[str, Any]]) -> dict[str, Any]:
    """Tasks 6, 7, 8: Compute machine-level production/maintenance insights, identify high-risk assets, and detail DEMO-M03 & DEMO-M06."""
    machines_meta = cleaned["pdm_machines"].set_index("machine_id")
    mfg = cleaned["mfg005"]
    telem = cleaned["pdm_telemetry"]
    errors = cleaned["pdm_errors"]
    failures = cleaned["pdm_failures"]
    maint = cleaned["pdm_maint"]
    ai4i = cleaned["ai4i"]

    insights: list[dict[str, Any]] = []
    scenario_details: dict[str, Any] = {}

    for rec in unified_records:
        asset_id = rec["demo_asset_id"]
        meta = machines_meta.loc[asset_id]
        m_mfg = mfg[mfg["machine_id"] == asset_id].sort_values("timestamp")
        m_tel = telem[telem["machine_id"] == asset_id].sort_values("datetime")
        m_err = errors[errors["machine_id"] == asset_id]
        m_fail = failures[failures["machine_id"] == asset_id]
        m_maint = maint[maint["machine_id"] == asset_id]
        m_ai4i = ai4i[ai4i["demo_asset_id"] == asset_id]

        min_mat_pct = float(m_mfg["material_available_pct"].min())
        min_wf_ratio = float((m_mfg["available_workforce"] / m_mfg["planned_workforce"].clip(lower=1)).min())
        max_vib = float(m_tel["vibration"].max())
        max_temp_k = float(m_ai4i["Process_temperature_K"].max())
        has_pdm_fail = len(m_fail) > 0
        has_ai4i_fail = int(m_ai4i["Machine_failure"].sum()) > 0

        # Heuristic operational signal intensity (explicitly NOT an ML accuracy claim)
        eff_ratio = float(rec["avg_actual_quantity"]) / max(1.0, float(rec["avg_planned_quantity"]))
        defect_rate = float(rec["total_defects"]) / max(1.0, float(rec["avg_actual_quantity"]) * float(rec["production_events"]))
        signal_prob = min(
            0.95,
            0.15
            + (0.35 if has_pdm_fail else 0.0)
            + (0.25 if has_ai4i_fail else 0.0)
            + (0.15 if max_vib >= 48.0 else 0.0)
            + (0.12 if min_mat_pct < 60.0 else 0.0),
        )
        health_idx = max(25.0, 100.0 - (32.0 if has_pdm_fail else 0.0) - (18.0 if has_ai4i_fail else 0.0) - max(0.0, max_vib - 38.0) * 1.1)

        risk = calculate_risk_profile(
            RiskInput(
                ml_failure_probability=signal_prob,
                ml_disruption_probability=signal_prob,
                anomaly_score_norm=min(1.0, max(0.0, (max_vib - 35.0) / 20.0)),
                machine_health_index=health_idx,
                oee_overall=max(0.3, eff_ratio - float(rec["total_downtime_minutes"]) / 1440.0),
                defect_rate_ppm=defect_rate * 1_000_000.0,
                material_availability_ratio=min_mat_pct / 100.0,
                workforce_availability_ratio=min_wf_ratio,
                delivery_urgency_score=0.75 if (has_pdm_fail or has_ai4i_fail) else 0.35,
            )
        )

        rc = analyze_root_causes(
            asset_id,
            {
                "vibration": max_vib,
                "process_temperature_k": max_temp_k,
                "material_availability_ratio": min_mat_pct / 100.0,
                "workforce_availability_ratio": min_wf_ratio,
                "defect_rate_ppm": defect_rate * 1_000_000.0,
            },
        )
        dt_hours = round(float(rec["total_downtime_minutes"]) / 60.0 + (4.0 if has_pdm_fail else 0.5), 2)
        impact = estimate_business_impact(
            disruption_probability=signal_prob,
            estimated_downtime_hours=dt_hours,
            defect_rate=defect_rate,
            material_shortage_units=int(max(0.0, (1.0 - min_mat_pct / 100.0) * 350.0)),
        )
        recs = generate_recommendations(asset_id, risk["risk_level"], rc["probable_contributing_factors"])

        item = {
            "demo_asset_id": asset_id,
            "line_id": str(m_mfg["production_line_id"].iloc[0]),
            "model": str(meta["model"]),
            "age_years": int(meta["age_years"]),
            "production_efficiency_pct": round(eff_ratio * 100.0, 1),
            "total_downtime_minutes": int(rec["total_downtime_minutes"]),
            "total_defects": int(rec["total_defects"]),
            "min_material_available_pct": round(min_mat_pct, 1),
            "min_workforce_ratio_pct": round(min_wf_ratio * 100.0, 1),
            "avg_voltage": round(float(rec["avg_voltage"]), 2),
            "avg_rotation": round(float(rec["avg_rotation"]), 1),
            "avg_vibration": round(float(rec["avg_vibration"]), 2),
            "max_vibration": round(max_vib, 2),
            "max_process_temp_k": round(max_temp_k, 2),
            "pdm_errors": int(len(m_err)),
            "pdm_failures": int(len(m_fail)),
            "pdm_maint_events": int(len(m_maint)),
            "ai4i_failures": int(rec["ai4i_demo_failure_count"]),
            "machine_health_index": round(health_idx, 1),
            "operational_risk_score": risk["operational_risk_score"],
            "risk_level": risk["risk_level"],
            "estimated_financial_impact_usd": impact["total_estimated_financial_impact_usd"],
            "high_risk_flag": bool(has_pdm_fail or has_ai4i_fail or risk["operational_risk_score"] >= 55.0),
            "is_synthetic": True,
        }
        insights.append(item)

        if asset_id in {"DEMO-M03", "DEMO-M06"}:
            scenario_details[asset_id] = {
                "summary": item,
                "risk_profile": risk,
                "root_cause_analysis": rc,
                "business_impact": impact,
                "recommendations": recs,
                "telemetry_timeline": [
                    {
                        "timestamp": pd.Timestamp(r.datetime).strftime("%m-%d %H:%M"),
                        "volt": float(r.volt),
                        "rotate": float(r.rotate),
                        "pressure": float(r.pressure),
                        "vibration": float(r.vibration),
                    }
                    for r in m_tel.itertuples(index=False)
                ],
                "mfg_events": [
                    {
                        "event_id": r.event_id,
                        "timestamp": pd.Timestamp(r.timestamp).strftime("%m-%d %H:%M"),
                        "planned_quantity": int(r.planned_quantity),
                        "actual_quantity": int(r.actual_quantity),
                        "downtime_minutes": int(r.downtime_minutes),
                        "available_workforce": int(r.available_workforce),
                        "planned_workforce": int(r.planned_workforce),
                        "material_available_pct": float(r.material_available_pct),
                    }
                    for r in m_mfg.itertuples(index=False)
                ],
                "maintenance_and_failure_events": {
                    "maintenance": [
                        {"timestamp": pd.Timestamp(r.datetime).strftime("%Y-%m-%d %H:%M"), "comp": r.comp}
                        for r in m_maint.itertuples(index=False)
                    ],
                    "errors": [
                        {"timestamp": pd.Timestamp(r.datetime).strftime("%Y-%m-%d %H:%M"), "errorID": r.errorID}
                        for r in m_err.itertuples(index=False)
                    ],
                    "failures": [
                        {"timestamp": pd.Timestamp(r.datetime).strftime("%Y-%m-%d %H:%M"), "failure": r.failure}
                        for r in m_fail.itertuples(index=False)
                    ],
                    "ai4i_failures": [
                        {
                            "demo_record_id": r.demo_record_id,
                            "Type": r.Type,
                            "Process_temperature_K": float(r.Process_temperature_K),
                            "Air_temperature_K": float(r.Air_temperature_K),
                            "HDF": int(r.HDF),
                        }
                        for r in m_ai4i[m_ai4i["Machine_failure"] == 1].itertuples(index=False)
                    ],
                },
                "is_synthetic": True,
            }

    insights.sort(key=lambda x: x["operational_risk_score"], reverse=True)
    high_risk_machines = [i["demo_asset_id"] for i in insights if i["high_risk_flag"]]
    return {
        "machine_insights": insights,
        "high_risk_machines": high_risk_machines,
        "early_warning_scenarios": scenario_details,
    }


def run_demo_pipeline() -> dict[str, Any]:
    DEMO_OUT_DIR.mkdir(parents=True, exist_ok=True)
    tables = load_all_demo_csvs()
    schema_reports = inspect_and_validate_schemas(tables)
    cleaned = preprocess_demo_tables(tables)
    crosswalk_validation = test_crosswalk_mapping(cleaned)
    unified_comparison = generate_and_compare_unified(cleaned)
    insights_bundle = compute_machine_insights_and_scenarios(cleaned, unified_comparison["generated_records"])

    result = {
        "provenance_disclaimer": (
            "100% SYNTHETIC DEMONSTRATION DATA ONLY. These files are schema-inspired samples from "
            "production_disruption_demo_dataset, NOT official records from MFG-005, Microsoft PdM, or UCI AI4I. "
            "Not used for ML training or accuracy claims."
        ),
        "schema_validation": schema_reports,
        "crosswalk_validation": crosswalk_validation,
        "unified_comparison": {
            "exact_match": unified_comparison["exact_match"],
            "generated_rows": unified_comparison["generated_rows"],
            "reference_rows": unified_comparison["reference_rows"],
            "max_column_abs_diff": unified_comparison["max_column_abs_diff"],
        },
        "machine_insights": insights_bundle["machine_insights"],
        "high_risk_machines": insights_bundle["high_risk_machines"],
        "early_warning_scenarios": insights_bundle["early_warning_scenarios"],
    }

    (DEMO_OUT_DIR / "demo_pipeline_report.json").write_text(
        json.dumps(result, indent=2, default=str),
        encoding="utf-8",
    )
    logger.info(
        "Demo pipeline complete: %d schemas validated, unified_exact_match=%s, high_risk=%s",
        len(schema_reports),
        unified_comparison["exact_match"],
        insights_bundle["high_risk_machines"],
    )
    return result


if __name__ == "__main__":
    out = run_demo_pipeline()
    print(json.dumps({
        "provenance": out["provenance_disclaimer"],
        "schemas_valid": all(s["schema_valid"] for s in out["schema_validation"]),
        "crosswalk_passed": out["crosswalk_validation"]["all_passed"],
        "unified_exact_match": out["unified_comparison"]["exact_match"],
        "high_risk_machines": out["high_risk_machines"],
    }, indent=2))
