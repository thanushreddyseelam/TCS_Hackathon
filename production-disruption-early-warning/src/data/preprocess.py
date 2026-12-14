"""Phase 2: Independent preprocessing and validation of MFG-005, Microsoft PdM, and UCI AI4I 2020."""

from __future__ import annotations

import json
import logging
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
)
logger = logging.getLogger(__name__)

PROJECT_ROOT = Path(__file__).resolve().parents[2]
RAW_DIR = PROJECT_ROOT / "data" / "raw"
PROCESSED_DIR = PROJECT_ROOT / "data" / "processed"
REPORTS_DIR = PROJECT_ROOT / "data" / "reports"


def add_iqr_outlier_flags(df: pd.DataFrame, columns: list[str]) -> tuple[pd.DataFrame, dict[str, int]]:
    outlier_counts: dict[str, int] = {}
    for col in columns:
        if col not in df.columns:
            continue
        s = pd.to_numeric(df[col], errors="coerce")
        q1 = s.quantile(0.25)
        q3 = s.quantile(0.75)
        iqr = q3 - q1
        if pd.notna(iqr) and iqr > 0:
            lower = q1 - 1.5 * iqr
            upper = q3 + 1.5 * iqr
            flag = ((s < lower) | (s > upper)).astype(int)
        else:
            flag = pd.Series(0, index=df.index, dtype=int)
        df[f"{col}_outlier_flag"] = flag
        outlier_counts[col] = int(flag.sum())
    return df, outlier_counts


def preprocess_mfg005() -> dict[str, Any]:
    raw_path = RAW_DIR / "mfg005" / "mfg005_synthetic_line_performance.csv"
    takt_path = RAW_DIR / "mfg005" / "throughput_vs_takt.csv"
    df = pd.read_csv(raw_path)
    takt_df = pd.read_csv(takt_path)

    initial_rows = len(df)
    dup_count = int(df.duplicated().sum())
    if dup_count > 0:
        df = df.drop_duplicates().copy()

    # Preserve raw timestamp and parse chronologically
    df["shift_date_raw"] = df["shift_date"].astype(str)
    df["shift_date"] = pd.to_datetime(df["shift_date"], errors="coerce")
    invalid_ts = int(df["shift_date"].isna().sum())
    df = df.dropna(subset=["shift_date"]).sort_values(["shift_date", "shift_number", "line_id"]).reset_index(drop=True)

    df["year"] = df["shift_date"].dt.year
    df["month"] = df["shift_date"].dt.month
    df["day"] = df["shift_date"].dt.day
    df["day_of_week"] = df["shift_date"].dt.dayofweek

    # Merge takt_uph and throughput_vs_takt_gap if 1:1 keyed
    takt_df["shift_date"] = pd.to_datetime(takt_df["shift_date"], errors="coerce")
    takt_cols = takt_df[["line_id", "shift_date", "shift_number", "takt_uph", "throughput_vs_takt_gap"]].drop_duplicates(
        subset=["line_id", "shift_date", "shift_number"]
    )
    if len(takt_cols) == len(takt_df):
        df = df.merge(takt_cols, on=["line_id", "shift_date", "shift_number"], how="left")

    # Missing value handling for coolant_consumption_litres (78% missing where non-machining lines don't use coolant)
    df["coolant_consumption_missing"] = df["coolant_consumption_litres"].isna().astype(int)
    line_type_medians = df.groupby("line_type")["coolant_consumption_litres"].transform("median")
    global_coolant_median = float(df["coolant_consumption_litres"].median())
    df["coolant_consumption_litres_imputed"] = (
        df["coolant_consumption_litres"].fillna(line_type_medians).fillna(global_coolant_median)
    )

    # Standardize yes/no flags to binary 0/1 while preserving clean categorical strings
    yes_no_cols = [
        "equipment_failure_flag",
        "planned_maintenance_flag",
        "ergonomic_incident_flag",
        "operator_variance_flag",
        "spc_control_chart_flag",
        "control_chart_out_of_control",
        "quality_alert_issued",
        "customer_complaint_flag",
    ]
    for col in yes_no_cols:
        if col in df.columns:
            df[f"{col}_raw"] = df[col].astype(str).str.strip().str.lower()
            df[col] = df[f"{col}_raw"].map({"yes": 1, "no": 0, "true": 1, "false": 0, "1": 1, "0": 0}).fillna(0).astype(int)

    # Standardize categorical string columns
    cat_cols = [
        "plant_id",
        "line_id",
        "work_center_id",
        "product_family",
        "line_type",
        "automation_level",
        "line_configuration",
        "industry_sector",
        "maintenance_type_last",
        "operator_skill_level_avg",
        "primary_defect_type",
        "secondary_defect_type",
    ]
    for col in cat_cols:
        if col in df.columns:
            df[col] = df[col].astype(str).str.strip()

    # Flag outliers while preserving raw values
    outlier_cols = [
        "downtime_unplanned_minutes",
        "defect_rate_ppm",
        "actual_cycle_time_avg_seconds",
        "total_downtime_cost_usd",
    ]
    df, outlier_counts = add_iqr_outlier_flags(df, outlier_cols)

    # Range validation checks
    validations = {
        "oee_availability_in_0_1": bool(((df["oee_availability"] >= 0) & (df["oee_availability"] <= 1)).all()),
        "oee_overall_in_0_1": bool(((df["oee_overall"] >= 0) & (df["oee_overall"] <= 1)).all()),
        "planned_qty_positive": bool((df["planned_production_quantity"] > 0).all()),
        "actual_qty_non_negative": bool((df["actual_production_quantity"] >= 0).all()),
        "chronological_sorted": bool(df["shift_date"].is_monotonic_increasing),
    }

    out_path = PROCESSED_DIR / "mfg005_cleaned.csv"
    df.to_csv(out_path, index=False)
    logger.info("Saved %s (%d rows, %d cols)", out_path.name, len(df), len(df.columns))

    return {
        "source": "mfg005",
        "output_file": str(out_path),
        "initial_rows": initial_rows,
        "final_rows": len(df),
        "duplicates_removed": dup_count,
        "invalid_timestamps_removed": invalid_ts,
        "coolant_missing_preserved_indicator": int(df["coolant_consumption_missing"].sum()),
        "outlier_flags": outlier_counts,
        "validations": validations,
    }


def preprocess_microsoft_pdm() -> dict[str, Any]:
    raw_dir = RAW_DIR / "microsoft_pdm"
    summary: dict[str, Any] = {"source": "microsoft_pdm", "tables": {}}

    # 1. Machines
    machines = pd.read_csv(raw_dir / "PdM_machines.csv")
    m_dups = int(machines.duplicated().sum())
    machines = machines.drop_duplicates().sort_values("machineID").reset_index(drop=True)
    machines["model"] = machines["model"].astype(str).str.strip().str.lower()
    model_map = {"model1": 1, "model2": 2, "model3": 3, "model4": 4}
    machines["model_code"] = machines["model"].map(model_map).fillna(0).astype(int)
    m_out = PROCESSED_DIR / "microsoft_machines_cleaned.csv"
    machines.to_csv(m_out, index=False)
    summary["tables"]["machines"] = {
        "output_file": str(m_out),
        "final_rows": len(machines),
        "duplicates_removed": m_dups,
        "age_min": int(machines["age"].min()),
        "age_max": int(machines["age"].max()),
    }

    # 2. Telemetry
    telem = pd.read_csv(raw_dir / "PdM_telemetry.csv")
    t_init = len(telem)
    t_dups = int(telem.duplicated(subset=["machineID", "datetime"]).sum())
    if t_dups > 0:
        telem = telem.drop_duplicates(subset=["machineID", "datetime"]).copy()
    telem["datetime_raw"] = telem["datetime"].astype(str)
    telem["datetime"] = pd.to_datetime(telem["datetime"], errors="coerce")
    t_invalid_ts = int(telem["datetime"].isna().sum())
    telem = telem.dropna(subset=["datetime"]).sort_values(["machineID", "datetime"]).reset_index(drop=True)

    telem["hour"] = telem["datetime"].dt.hour
    telem["day"] = telem["datetime"].dt.day
    telem["month"] = telem["datetime"].dt.month
    telem["day_of_week"] = telem["datetime"].dt.dayofweek
    # Shift assignment: 06-14 -> Shift 1, 14-22 -> Shift 2, 22-06 -> Shift 3
    telem["shift_number"] = np.where(
        (telem["hour"] >= 6) & (telem["hour"] < 14),
        1,
        np.where((telem["hour"] >= 14) & (telem["hour"] < 22), 2, 3),
    )

    sensor_cols = ["volt", "rotate", "pressure", "vibration"]
    telem, t_outliers = add_iqr_outlier_flags(telem, sensor_cols)
    t_out = PROCESSED_DIR / "microsoft_telemetry_cleaned.csv"
    telem.to_csv(t_out, index=False)
    logger.info("Saved %s (%d rows, %d cols)", t_out.name, len(telem), len(telem.columns))
    summary["tables"]["telemetry"] = {
        "output_file": str(t_out),
        "initial_rows": t_init,
        "final_rows": len(telem),
        "duplicates_removed": t_dups,
        "invalid_timestamps_removed": t_invalid_ts,
        "outlier_flags": t_outliers,
        "all_sensors_positive": bool((telem[sensor_cols] > 0).all().all()),
    }

    # 3. Errors
    errors = pd.read_csv(raw_dir / "PdM_errors.csv")
    e_init = len(errors)
    e_dups = int(errors.duplicated().sum())
    errors = errors.drop_duplicates().copy()
    errors["datetime_raw"] = errors["datetime"].astype(str)
    errors["datetime"] = pd.to_datetime(errors["datetime"], errors="coerce")
    errors = errors.dropna(subset=["datetime"]).sort_values(["machineID", "datetime"]).reset_index(drop=True)
    errors["errorID"] = errors["errorID"].astype(str).str.strip().str.lower()
    e_out = PROCESSED_DIR / "microsoft_errors_cleaned.csv"
    errors.to_csv(e_out, index=False)
    summary["tables"]["errors"] = {
        "output_file": str(e_out),
        "initial_rows": e_init,
        "final_rows": len(errors),
        "duplicates_removed": e_dups,
    }

    # 4. Failures
    failures = pd.read_csv(raw_dir / "PdM_failures.csv")
    f_init = len(failures)
    f_dups = int(failures.duplicated().sum())
    failures = failures.drop_duplicates().copy()
    failures["datetime_raw"] = failures["datetime"].astype(str)
    failures["datetime"] = pd.to_datetime(failures["datetime"], errors="coerce")
    failures = failures.dropna(subset=["datetime"]).sort_values(["machineID", "datetime"]).reset_index(drop=True)
    failures["failure"] = failures["failure"].astype(str).str.strip().str.lower()
    f_out = PROCESSED_DIR / "microsoft_failures_cleaned.csv"
    failures.to_csv(f_out, index=False)
    summary["tables"]["failures"] = {
        "output_file": str(f_out),
        "initial_rows": f_init,
        "final_rows": len(failures),
        "duplicates_removed": f_dups,
    }

    # 5. Maintenance
    maint = pd.read_csv(raw_dir / "PdM_maint.csv")
    mt_init = len(maint)
    mt_dups = int(maint.duplicated().sum())
    maint = maint.drop_duplicates().copy()
    maint["datetime_raw"] = maint["datetime"].astype(str)
    maint["datetime"] = pd.to_datetime(maint["datetime"], errors="coerce")
    maint = maint.dropna(subset=["datetime"]).sort_values(["machineID", "datetime"]).reset_index(drop=True)
    maint["comp"] = maint["comp"].astype(str).str.strip().str.lower()
    mt_out = PROCESSED_DIR / "microsoft_maintenance_cleaned.csv"
    maint.to_csv(mt_out, index=False)
    summary["tables"]["maintenance"] = {
        "output_file": str(mt_out),
        "initial_rows": mt_init,
        "final_rows": len(maint),
        "duplicates_removed": mt_dups,
    }

    return summary


def preprocess_ai4i() -> dict[str, Any]:
    raw_path = RAW_DIR / "ai4i" / "ai4i2020.csv"
    df = pd.read_csv(raw_path)
    init_rows = len(df)
    dups = int(df.duplicated().sum())
    if dups > 0:
        df = df.drop_duplicates().copy()

    rename_map = {
        "UDI": "udi",
        "Product ID": "product_id",
        "Type": "product_type",
        "Air temperature [K]": "air_temperature_k",
        "Process temperature [K]": "process_temperature_k",
        "Rotational speed [rpm]": "rotational_speed_rpm",
        "Torque [Nm]": "torque_nm",
        "Tool wear [min]": "tool_wear_min",
        "Machine failure": "machine_failure",
        "TWF": "twf",
        "HDF": "hdf",
        "PWF": "pwf",
        "OSF": "osf",
        "RNF": "rnf",
    }
    df = df.rename(columns=rename_map)

    df["product_type"] = df["product_type"].astype(str).str.strip().str.upper()
    df["product_type_code"] = df["product_type"].map({"L": 0, "M": 1, "H": 2}).fillna(-1).astype(int)

    # Unit conversions (preserving Kelvin columns intact)
    df["air_temperature_c"] = (df["air_temperature_k"] - 273.15).round(2)
    df["process_temperature_c"] = (df["process_temperature_k"] - 273.15).round(2)

    # Derive primary failure mode label for explainability / multi-mode inspection
    mode_cols = ["twf", "hdf", "pwf", "osf", "rnf"]
    def derive_failure_mode(row: pd.Series) -> str:
        active = [m.upper() for m in mode_cols if int(row[m]) == 1]
        if active:
            return "+".join(active)
        if int(row["machine_failure"]) == 1:
            return "UNSPECIFIED"
        return "NONE"

    df["failure_mode"] = df.apply(derive_failure_mode, axis=1)

    num_cols = [
        "air_temperature_k",
        "process_temperature_k",
        "rotational_speed_rpm",
        "torque_nm",
        "tool_wear_min",
    ]
    df, outlier_counts = add_iqr_outlier_flags(df, num_cols)

    validations = {
        "udi_unique": bool(df["udi"].is_unique),
        "binary_machine_failure": bool(df["machine_failure"].isin([0, 1]).all()),
        "positive_rpm": bool((df["rotational_speed_rpm"] > 0).all()),
        "positive_torque": bool((df["torque_nm"] > 0).all()),
        "non_negative_tool_wear": bool((df["tool_wear_min"] >= 0).all()),
    }

    out_path = PROCESSED_DIR / "ai4i_cleaned.csv"
    df.to_csv(out_path, index=False)
    logger.info("Saved %s (%d rows, %d cols)", out_path.name, len(df), len(df.columns))

    return {
        "source": "ai4i",
        "output_file": str(out_path),
        "initial_rows": init_rows,
        "final_rows": len(df),
        "duplicates_removed": dups,
        "failure_rate_pct": round(float(df["machine_failure"].mean() * 100), 3),
        "outlier_flags": outlier_counts,
        "validations": validations,
    }


def run_preprocessing() -> dict[str, Any]:
    PROCESSED_DIR.mkdir(parents=True, exist_ok=True)
    REPORTS_DIR.mkdir(parents=True, exist_ok=True)
    report = {
        "mfg005": preprocess_mfg005(),
        "microsoft_pdm": preprocess_microsoft_pdm(),
        "ai4i": preprocess_ai4i(),
    }
    log_path = REPORTS_DIR / "preprocessing_log.json"
    log_path.write_text(json.dumps(report, indent=2), encoding="utf-8")
    logger.info("Preprocessing complete. Log written to %s", log_path)
    return report


if __name__ == "__main__":
    result = run_preprocessing()
    print(json.dumps(result, indent=2))
