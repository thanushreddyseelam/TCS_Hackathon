"""Leak-free chronological & physical feature engineering for all ML tasks."""

from __future__ import annotations

import logging
from pathlib import Path

import numpy as np
import pandas as pd

logger = logging.getLogger(__name__)

PROJECT_ROOT = Path(__file__).resolve().parents[2]
PROCESSED_DIR = PROJECT_ROOT / "data" / "processed"


def build_microsoft_failure_features(horizon_hours: int = 24) -> pd.DataFrame:
    """Construct strict causal rolling telemetry + error + maintenance features and future failure label."""
    telem = pd.read_csv(PROCESSED_DIR / "microsoft_telemetry_cleaned.csv")
    machines = pd.read_csv(PROCESSED_DIR / "microsoft_machines_cleaned.csv")
    errors = pd.read_csv(PROCESSED_DIR / "microsoft_errors_cleaned.csv")
    failures = pd.read_csv(PROCESSED_DIR / "microsoft_failures_cleaned.csv")
    maint = pd.read_csv(PROCESSED_DIR / "microsoft_maintenance_cleaned.csv")

    telem["datetime"] = pd.to_datetime(telem["datetime"])
    errors["datetime"] = pd.to_datetime(errors["datetime"])
    failures["datetime"] = pd.to_datetime(failures["datetime"])
    maint["datetime"] = pd.to_datetime(maint["datetime"])

    telem = telem.sort_values(["machineID", "datetime"]).reset_index(drop=True)

    sensor_cols = ["volt", "rotate", "pressure", "vibration"]
    grouped = telem.groupby("machineID", sort=False)
    for col in sensor_cols:
        telem[f"{col}_mean_6h"] = grouped[col].transform(lambda s: s.rolling(6, min_periods=1).mean())
        telem[f"{col}_std_6h"] = grouped[col].transform(lambda s: s.rolling(6, min_periods=1).std()).fillna(0.0)
        telem[f"{col}_mean_24h"] = grouped[col].transform(lambda s: s.rolling(24, min_periods=1).mean())
        telem[f"{col}_std_24h"] = grouped[col].transform(lambda s: s.rolling(24, min_periods=1).std()).fillna(0.0)
        telem[f"{col}_delta_24h"] = telem[col] - telem[f"{col}_mean_24h"]

    err_hourly = (
        errors.groupby(["machineID", "datetime"])
        .size()
        .reset_index(name="error_event_count")
    )
    telem = telem.merge(err_hourly, on=["machineID", "datetime"], how="left")
    telem["error_event_count"] = telem["error_event_count"].fillna(0.0)
    telem["error_count_24h"] = (
        telem.groupby("machineID", sort=False)["error_event_count"]
        .transform(lambda s: s.rolling(24, min_periods=1).sum())
    )
    telem["error_count_48h"] = (
        telem.groupby("machineID", sort=False)["error_event_count"]
        .transform(lambda s: s.rolling(48, min_periods=1).sum())
    )

    maint_dedup = maint[["machineID", "datetime"]].drop_duplicates().sort_values("datetime")
    maint_dedup["last_maint_time"] = maint_dedup["datetime"]
    telem_sorted_dt = telem.sort_values("datetime")
    telem_merged = pd.merge_asof(
        telem_sorted_dt,
        maint_dedup,
        on="datetime",
        by="machineID",
        direction="backward",
    )
    telem_merged["hours_since_last_maint"] = (
        (telem_merged["datetime"] - telem_merged["last_maint_time"]).dt.total_seconds() / 3600.0
    ).fillna(720.0)
    telem_merged = telem_merged.drop(columns=["last_maint_time"])

    telem_merged = telem_merged.merge(machines[["machineID", "age", "model_code"]], on="machineID", how="left")

    fail_dedup = failures[["machineID", "datetime", "failure"]].drop_duplicates().sort_values("datetime")
    fail_dedup["next_failure_time"] = fail_dedup["datetime"]
    telem_labeled = pd.merge_asof(
        telem_merged.sort_values("datetime"),
        fail_dedup[["machineID", "datetime", "next_failure_time", "failure"]],
        on="datetime",
        by="machineID",
        direction="forward",
        allow_exact_matches=False,
    )
    hours_to_failure = (
        (telem_labeled["next_failure_time"] - telem_labeled["datetime"]).dt.total_seconds() / 3600.0
    )
    telem_labeled["hours_to_next_failure"] = hours_to_failure
    telem_labeled["failure_next_24h"] = ((hours_to_failure.notna()) & (hours_to_failure <= horizon_hours)).astype(int)
    telem_labeled["next_failure_type"] = np.where(
        telem_labeled["failure_next_24h"] == 1, telem_labeled["failure"].fillna("unknown"), "none"
    )
    telem_labeled = telem_labeled.drop(columns=["next_failure_time", "failure"]).sort_values(["machineID", "datetime"]).reset_index(drop=True)
    return telem_labeled


def build_ai4i_features(df: pd.DataFrame | None = None) -> pd.DataFrame:
    """Add thermodynamic & mechanical interaction features to AI4I 2020 without touching labels."""
    if df is None:
        df = pd.read_csv(PROCESSED_DIR / "ai4i_cleaned.csv")
    out = df.copy()
    out["temp_diff_k"] = out["process_temperature_k"] - out["air_temperature_k"]
    out["power_w"] = out["torque_nm"] * out["rotational_speed_rpm"] * (2.0 * np.pi / 60.0)
    out["overstrain_index"] = out["torque_nm"] * out["tool_wear_min"]
    out["torque_speed_ratio"] = out["torque_nm"] / out["rotational_speed_rpm"].clip(lower=1.0)
    out["heat_dissipation_risk"] = out["temp_diff_k"] * (1400.0 / out["rotational_speed_rpm"].clip(lower=1.0))
    out["wear_power_interaction"] = out["tool_wear_min"] * out["power_w"] / 1000.0
    return out


def build_mfg005_operational_features(df: pd.DataFrame | None = None) -> pd.DataFrame:
    """Build strictly causal lagged & expanding line-level features for disruption & quality prediction."""
    if df is None:
        df = pd.read_csv(PROCESSED_DIR / "mfg005_cleaned.csv")
    out = df.copy()
    out["shift_date"] = pd.to_datetime(out["shift_date"])
    out = out.sort_values(["line_id", "shift_date", "shift_number"]).reset_index(drop=True)

    skill_map = {"trainee": 1, "semi_skilled": 2, "skilled": 3, "multi_skilled": 4, "expert": 5}
    auto_map = {"manual": 1, "semi_automated": 2, "cobotic": 3, "highly_automated": 4, "lights_out": 5}
    maint_map = {"emergency": 0, "corrective": 1, "preventive": 2, "predictive": 3}

    out["operator_skill_code"] = out["operator_skill_level_avg"].astype(str).str.lower().map(skill_map).fillna(3).astype(int)
    out["automation_level_code"] = out["automation_level"].astype(str).str.lower().map(auto_map).fillna(2).astype(int)
    out["maintenance_type_code"] = out["maintenance_type_last"].astype(str).str.lower().map(maint_map).fillna(2).astype(int)
    out["staffing_ratio"] = out["operator_headcount_actual"] / out["operator_headcount_planned"].clip(lower=1)
    out["staffing_deficit"] = (out["operator_headcount_planned"] - out["operator_headcount_actual"]).clip(lower=0)
    out["demand_load_ratio"] = out["planned_production_quantity"] / (
        (out["planned_production_time_minutes"] * 60.0 / out["designed_cycle_time_seconds"].clip(lower=1.0)).clip(lower=1.0)
    )
    out["condition_age_ratio"] = out["equipment_condition_score"] / (out["equipment_age_years"] + 1.0)
    out["takt_design_slack_sec"] = out["takt_time_seconds"] - out["designed_cycle_time_seconds"]

    # Explicit non-leaky operational targets
    out["disruption_target"] = (
        (out["equipment_failure_flag"] == 1)
        | (out["downtime_unplanned_minutes"] > 45.0)
        | (out["output_variance_pct"] < -25.0)
    ).astype(int)

    out["quality_deviation_target"] = (
        (out["quality_alert_issued"] == 1)
        | (out["control_chart_out_of_control"] == 1)
        | (out["defect_rate_ppm"] > 12000.0)
    ).astype(int)

    # Strictly causal lagged historical performance per production line (shift - 1, roll3, roll5, expanding mean)
    g = out.groupby("line_id", sort=False)
    lag_source_cols = [
        "oee_overall",
        "oee_availability",
        "oee_performance",
        "oee_quality",
        "downtime_unplanned_minutes",
        "downtime_category_material",
        "downtime_category_mechanical",
        "downtime_category_electrical",
        "downtime_category_tooling",
        "bottleneck_utilisation_pct",
        "defect_rate_ppm",
        "first_pass_yield_pct",
        "sigma_level",
        "cpk_primary_characteristic",
        "cp_primary_characteristic",
        "actual_cycle_time_avg_seconds",
        "energy_per_good_unit_kwh",
        "mtbf_minutes",
        "mttr_minutes",
        "changeover_time_minutes",
        "wip_queue_avg_units",
        "equipment_failure_flag",
        "quality_alert_issued",
        "control_chart_out_of_control",
        "disruption_target",
        "quality_deviation_target",
    ]
    lag_frames = {}
    for col in lag_source_cols:
        shifted = g[col].shift(1)
        line_prior_mean = shifted.groupby(out["line_id"]).transform(lambda s: s.expanding(min_periods=1).mean())
        global_med = float(out[col].median())
        lag_frames[f"{col}_lag1"] = shifted.fillna(line_prior_mean).fillna(global_med)
        lag_frames[f"{col}_roll3"] = (
            shifted.groupby(out["line_id"])
            .transform(lambda s: s.rolling(3, min_periods=1).mean())
            .fillna(global_med)
        )
        lag_frames[f"{col}_exp_mean"] = line_prior_mean.fillna(global_med)

    out = pd.concat([out, pd.DataFrame(lag_frames, index=out.index)], axis=1)
    out["changeover_demand_stress"] = out["changeover_time_minutes_lag1"] * out["demand_load_ratio"]
    out["cycle_degradation_ratio"] = out["actual_cycle_time_avg_seconds_lag1"] / out["designed_cycle_time_seconds"].clip(lower=1.0)

    return out.sort_values(["shift_date", "shift_number", "line_id"]).reset_index(drop=True)
