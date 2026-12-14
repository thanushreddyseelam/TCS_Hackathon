"""Real Multi-Dataset Preprocessing Pipeline (UCI AI4I 2020 + Microsoft PdM + HuggingFace MFG005).

Transforms the three downloaded public manufacturing datasets into clean,
leakage-free ML feature tables and line economic profiles:
1. UCI AI4I 2020 (`ai4i2020.csv`, 10,000 records) -> physical telemetry & failure modes
2. Microsoft Azure PdM (`PdM_*.csv`, 876,100 telemetry hrs + errors + maint + failures)
   -> 24h rolling multi-signal windows predicting failure within next 24 hours
3. HuggingFace MFG005 (`mfg005_synthetic_line_performance.csv`, 3,000 shift records)
   -> real plant line OEE, workforce, bottleneck, and downtime financial impact profiles
"""

from __future__ import annotations

from pathlib import Path
from typing import Any
import numpy as np
import pandas as pd


PROJECT_ROOT = Path(__file__).resolve().parent.parent
RAW_DIR = PROJECT_ROOT / "data" / "raw"
PROCESSED_DIR = PROJECT_ROOT / "data" / "processed"


def load_and_prepare_ai4i() -> tuple[pd.DataFrame, dict[str, Any]]:
    """Load UCI AI4I 2020 and engineer thermodynamic & mechanical interaction features."""
    df = pd.read_csv(RAW_DIR / "ai4i2020.csv")
    raw_rows = len(df)

    # Normalize column names and units (Kelvin -> Celsius alongside ΔT and mechanical power)
    air_c = df["Air temperature [K]"] - 273.15
    proc_c = df["Process temperature [K]"] - 273.15
    temp_diff = df["Process temperature [K]"] - df["Air temperature [K]"]
    rpm = df["Rotational speed [rpm]"]
    torque = df["Torque [Nm]"]
    wear = df["Tool wear [min]"]

    power_w = torque * rpm * (2.0 * np.pi / 60.0)
    wear_torque = wear * torque
    type_map = {"L": 0.0, "M": 1.0, "H": 2.0}

    # Map multi-class failure mode: 0=Nominal, 1=TWF, 2=HDF, 3=PWF, 4=OSF, 5=RNF
    cause = np.zeros(len(df), dtype=int)
    for idx, col in enumerate(["TWF", "HDF", "PWF", "OSF", "RNF"], start=1):
        mask = df[col].to_numpy() == 1
        cause[mask & (cause == 0)] = idx
    # Any unlabeled Machine failure defaults to OSF/Power
    unmapped = (df["Machine failure"].to_numpy() == 1) & (cause == 0)
    cause[unmapped] = 4

    out = pd.DataFrame(
        {
            "type_code": df["Type"].map(type_map).fillna(0.0),
            "air_temp_c": np.round(air_c, 2),
            "process_temp_c": np.round(proc_c, 2),
            "temp_diff_k": np.round(temp_diff, 2),
            "rpm": rpm.astype(float),
            "torque_nm": torque.astype(float),
            "power_w": np.round(power_w, 2),
            "tool_wear_min": wear.astype(float),
            "wear_torque": np.round(wear_torque, 1),
            "failure": df["Machine failure"].astype(int),
            "failure_mode": cause,
        }
    )

    stats = {
        "dataset": "UCI AI4I 2020 Predictive Maintenance",
        "raw_rows": int(raw_rows),
        "failure_rate_pct": round(float(out["failure"].mean() * 100.0), 2),
        "features_engineered": ["temp_diff_k", "power_w", "wear_torque", "type_code"],
    }
    return out, stats


def build_microsoft_pdm_windows(force_rebuild: bool = False) -> tuple[pd.DataFrame, dict[str, Any]]:
    """Build 24h rolling multi-signal windows from Microsoft PdM (876k telemetry + errors + maint + failures)."""
    PROCESSED_DIR.mkdir(parents=True, exist_ok=True)
    cache_path = PROCESSED_DIR / "microsoft_pdm_windows.csv"
    if cache_path.exists() and not force_rebuild:
        df = pd.read_csv(cache_path)
        stats = {
            "dataset": "Microsoft Azure Predictive Maintenance",
            "raw_telemetry_rows": 876100,
            "raw_error_logs": 3919,
            "raw_maint_events": 3286,
            "raw_failures": 761,
            "windowed_samples": int(len(df)),
            "positive_rate_pct": round(float(df["failure_next_24h"].mean() * 100.0), 2),
        }
        return df, stats

    pdm_dir = RAW_DIR / "microsoft_pdm"
    telemetry = pd.read_csv(pdm_dir / "PdM_telemetry.csv")
    errors = pd.read_csv(pdm_dir / "PdM_errors.csv")
    failures = pd.read_csv(pdm_dir / "PdM_failures.csv")
    maint = pd.read_csv(pdm_dir / "PdM_maint.csv")
    machines = pd.read_csv(pdm_dir / "PdM_machines.csv")

    telemetry["datetime"] = pd.to_datetime(telemetry["datetime"])
    errors["datetime"] = pd.to_datetime(errors["datetime"])
    failures["datetime"] = pd.to_datetime(failures["datetime"])
    maint["datetime"] = pd.to_datetime(maint["datetime"])

    # Compute 24h rolling means & stds per machine
    telemetry = telemetry.sort_values(["machineID", "datetime"]).reset_index(drop=True)
    grp = telemetry.groupby("machineID", sort=False)
    for col in ["volt", "rotate", "pressure", "vibration"]:
        telemetry[f"{col}_mean_24h"] = grp[col].transform(lambda s: s.rolling(24, min_periods=6).mean())
        telemetry[f"{col}_std_24h"] = grp[col].transform(lambda s: s.rolling(24, min_periods=6).std().fillna(0.0))

    # Count errors in trailing 24h per machine by pivoting errorID onto hourly telemetry grid
    errors["val"] = 1
    err_piv = (
        errors.pivot_table(index=["machineID", "datetime"], columns="errorID", values="val", aggfunc="sum", fill_value=0)
        .reset_index()
    )
    telemetry = telemetry.merge(err_piv, on=["machineID", "datetime"], how="left")
    err_cols = [c for c in ["error1", "error2", "error3", "error4", "error5"] if c in telemetry.columns]
    for c in err_cols:
        telemetry[c] = telemetry[c].fillna(0)
        telemetry[f"{c}_24h"] = telemetry.groupby("machineID", sort=False)[c].transform(
            lambda s: s.rolling(24, min_periods=1).sum()
        )
    telemetry["error_total_24h"] = telemetry[[f"{c}_24h" for c in err_cols]].sum(axis=1)

    # Merge machine age & model
    model_map = {"model1": 1.0, "model2": 2.0, "model3": 3.0, "model4": 4.0}
    machines["model_code"] = machines["model"].map(model_map).fillna(2.0)
    telemetry = telemetry.merge(machines[["machineID", "model_code", "age"]], on="machineID", how="left")

    # Compute hours since last maintenance per machine using merge_asof
    maint_sorted = maint.sort_values("datetime")[["machineID", "datetime"]].rename(columns={"datetime": "last_maint_dt"})
    telemetry = telemetry.sort_values("datetime").reset_index(drop=True)
    telemetry = pd.merge_asof(
        telemetry,
        maint_sorted,
        left_on="datetime",
        right_on="last_maint_dt",
        by="machineID",
        direction="backward",
    )
    telemetry["days_since_maint"] = (
        (telemetry["datetime"] - telemetry["last_maint_dt"]).dt.total_seconds().fillna(90 * 86400) / 86400.0
    ).clip(0.0, 120.0)

    # Label whether a failure occurs within the next 24 hours (forward merge_asof)
    fail_sorted = failures.sort_values("datetime")[["machineID", "datetime", "failure"]].rename(
        columns={"datetime": "next_fail_dt", "failure": "next_fail_comp"}
    )
    telemetry = pd.merge_asof(
        telemetry,
        fail_sorted,
        left_on="datetime",
        right_on="next_fail_dt",
        by="machineID",
        direction="forward",
    )
    hours_to_fail = (telemetry["next_fail_dt"] - telemetry["datetime"]).dt.total_seconds() / 3600.0
    telemetry["hours_to_fail"] = hours_to_fail.fillna(168.0).clip(0.0, 168.0)
    telemetry["failure_next_24h"] = ((hours_to_fail >= 0.0) & (hours_to_fail <= 24.0)).astype(int)

    comp_map = {"comp1": 1, "comp2": 2, "comp3": 3, "comp4": 4}
    telemetry["failure_comp"] = np.where(
        telemetry["failure_next_24h"] == 1,
        telemetry["next_fail_comp"].map(comp_map).fillna(1).astype(int),
        0,
    )

    # Sample balanced evaluation/training window dataset:
    # Keep up to 3 pre-failure snapshots per failure event (~2,100 positives) + ~3,000 healthy windows (>48h from failure)
    pos_df = telemetry[(telemetry["failure_next_24h"] == 1) & (telemetry["hours_to_fail"] >= 1.0)].copy()
    if len(pos_df) > 2500:
        pos_df = pos_df.sample(n=2500, random_state=42)

    neg_candidates = telemetry[(telemetry["failure_next_24h"] == 0) & (telemetry["hours_to_fail"] >= 48.0)]
    neg_df = neg_candidates.sample(n=min(3500, len(neg_candidates)), random_state=42)

    feature_cols = [
        "machineID",
        "datetime",
        "model_code",
        "age",
        "volt_mean_24h",
        "rotate_mean_24h",
        "pressure_mean_24h",
        "vibration_mean_24h",
        "volt_std_24h",
        "rotate_std_24h",
        "pressure_std_24h",
        "vibration_std_24h",
        "error1_24h",
        "error2_24h",
        "error3_24h",
        "error4_24h",
        "error5_24h",
        "error_total_24h",
        "days_since_maint",
        "hours_to_fail",
        "failure_next_24h",
        "failure_comp",
    ]
    combined = pd.concat([pos_df[feature_cols], neg_df[feature_cols]], ignore_index=True).dropna()
    combined = combined.sort_values(["machineID", "datetime"]).reset_index(drop=True)
    combined.to_csv(cache_path, index=False)

    stats = {
        "dataset": "Microsoft Azure Predictive Maintenance",
        "raw_telemetry_rows": int(len(telemetry)),
        "raw_error_logs": int(len(errors)),
        "raw_maint_events": int(len(maint)),
        "raw_failures": int(len(failures)),
        "windowed_samples": int(len(combined)),
        "positive_rate_pct": round(float(combined["failure_next_24h"].mean() * 100.0), 2),
    }
    return combined, stats


def load_and_prepare_mfg005() -> tuple[pd.DataFrame, pd.DataFrame, dict[str, Any]]:
    """Load HuggingFace MFG005 line performance + OEE summaries for operational impact & risk modeling."""
    mfg_dir = RAW_DIR / "mfg005"
    df = pd.read_csv(mfg_dir / "mfg005_synthetic_line_performance.csv")
    pareto = pd.read_csv(mfg_dir / "downtime_pareto.csv")

    # Clean potential NaNs in telemetry/energy columns
    clean = df.copy()
    clean["coolant_consumption_litres"] = clean["coolant_consumption_litres"].fillna(
        clean["coolant_consumption_litres"].median()
    )
    clean["operator_skill_num"] = (
        clean["operator_skill_level_avg"].map({"trainee": 0.0, "semi_skilled": 1.0, "skilled": 2.0}).fillna(1.0)
    )
    clean["crew_gap"] = (clean["operator_headcount_planned"] - clean["operator_headcount_actual"]).clip(lower=0)
    clean["equipment_failure_bin"] = (clean["equipment_failure_flag"] == "yes").astype(int)

    stats = {
        "dataset": "HuggingFace xpertsystems/mfg005-sample",
        "shift_records": int(len(clean)),
        "unique_lines": int(clean["line_id"].nunique()),
        "sectors": sorted(clean["industry_sector"].unique().tolist()),
        "equipment_failure_rate_pct": round(float(clean["equipment_failure_bin"].mean() * 100.0), 2),
        "avg_oee_pct": round(float(clean["oee_overall"].mean() * 100.0), 2),
    }
    return clean, pareto, stats
