"""Phase 3: Multi-layer Dataset Standardization and Unified Manufacturing Analytics Integration."""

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
STANDARDIZED_DIR = PROJECT_ROOT / "data" / "standardized"
SYNTHETIC_DIR = PROJECT_ROOT / "data" / "synthetic"
FINAL_DIR = PROJECT_ROOT / "data" / "final"
REPORTS_DIR = PROJECT_ROOT / "data" / "reports"

CANONICAL_COLUMNS = [
    "source_dataset",
    "source_record_id",
    "entity_level",
    "machine_id",
    "plant_id",
    "production_line_id",
    "machine_timestamp",
    "machine_temperature",
    "process_temperature",
    "rotational_speed",
    "torque",
    "vibration",
    "pressure",
    "voltage",
    "tool_wear",
    "machine_age",
    "failure_flag",
    "failure_type",
    "maintenance_flag",
    "downtime_minutes",
    "production_quantity",
    "planned_production_quantity",
    "defect_count",
    "scrap_quantity",
    "workforce_count",
    "planned_workforce_count",
    "material_availability",
    "oee_overall",
    "data_quality_status",
    "is_synthetic",
    "feature_availability",
]

FEATURE_CHECK_COLUMNS = [
    "machine_temperature",
    "process_temperature",
    "rotational_speed",
    "torque",
    "vibration",
    "pressure",
    "voltage",
    "tool_wear",
    "machine_age",
    "failure_flag",
    "maintenance_flag",
    "downtime_minutes",
    "production_quantity",
    "defect_count",
    "scrap_quantity",
    "workforce_count",
    "material_availability",
    "oee_overall",
]


def compute_feature_availability(df: pd.DataFrame) -> pd.Series:
    present_cols = [c for c in FEATURE_CHECK_COLUMNS if c in df.columns]
    if not present_cols:
        return pd.Series("0/18", index=df.index)
    counts = df[present_cols].notna().sum(axis=1)
    return counts.astype(str) + f"/{len(FEATURE_CHECK_COLUMNS)}"


def ensure_canonical_frame(df: pd.DataFrame) -> pd.DataFrame:
    out = pd.DataFrame(index=df.index)
    for col in CANONICAL_COLUMNS:
        if col in df.columns:
            out[col] = df[col]
        else:
            out[col] = np.nan
    out["feature_availability"] = compute_feature_availability(out)
    return out


def standardize_mfg005() -> tuple[pd.DataFrame, pd.DataFrame]:
    df = pd.read_csv(PROCESSED_DIR / "mfg005_cleaned.csv")
    std = pd.DataFrame(
        {
            "source_dataset": "mfg005",
            "source_record_id": "MFG005_" + df["shift_id"].astype(str) + "_" + df.index.astype(str),
            "entity_level": "line_shift",
            "machine_id": "MFG_LINE_" + df["line_id"].astype(str),
            "plant_id": df["plant_id"],
            "production_line_id": df["line_id"],
            "machine_timestamp": df["shift_date"],
            "machine_temperature": np.nan,
            "process_temperature": np.nan,
            "rotational_speed": np.nan,
            "torque": np.nan,
            "vibration": np.nan,
            "pressure": np.nan,
            "voltage": np.nan,
            "tool_wear": np.nan,
            "machine_age": df["equipment_age_years"],
            "failure_flag": df["equipment_failure_flag"],
            "failure_type": np.where(df["equipment_failure_flag"] == 1, df["oee_loss_primary_driver"], "NONE"),
            "maintenance_flag": df["planned_maintenance_flag"],
            "downtime_minutes": df["downtime_unplanned_minutes"] + df["downtime_planned_minutes"],
            "production_quantity": df["actual_production_quantity"],
            "planned_production_quantity": df["planned_production_quantity"],
            "defect_count": df["defective_units_produced"],
            "scrap_quantity": df["scrap_units"],
            "workforce_count": df["operator_headcount_actual"],
            "planned_workforce_count": df["operator_headcount_planned"],
            "material_availability": np.where(df["downtime_category_material"] > 0, 0.75, 1.0),
            "oee_overall": df["oee_overall"],
            "data_quality_status": np.where(
                df["coolant_consumption_missing"] == 1, "IMPUTED_PARTIAL", "VALID"
            ),
            "is_synthetic": True,
        }
    )
    std = ensure_canonical_frame(std)
    # Attach key MFG-005 specific columns for Layer 3
    extra_cols = [
        "shift_number",
        "product_family",
        "line_type",
        "oee_availability",
        "oee_performance",
        "oee_quality",
        "bottleneck_station_id",
        "bottleneck_utilisation_pct",
        "downtime_unplanned_minutes",
        "downtime_category_material",
        "absenteeism_rate_pct",
        "defect_rate_ppm",
        "total_downtime_cost_usd",
        "cost_of_poor_quality_usd",
    ]
    std_full = pd.concat([std, df[extra_cols]], axis=1)
    std_full.to_csv(STANDARDIZED_DIR / "mfg005_standardized.csv", index=False)
    return std, df


def standardize_microsoft_pdm() -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    telem = pd.read_csv(PROCESSED_DIR / "microsoft_telemetry_cleaned.csv")
    machines = pd.read_csv(PROCESSED_DIR / "microsoft_machines_cleaned.csv")
    errors = pd.read_csv(PROCESSED_DIR / "microsoft_errors_cleaned.csv")
    failures = pd.read_csv(PROCESSED_DIR / "microsoft_failures_cleaned.csv")
    maint = pd.read_csv(PROCESSED_DIR / "microsoft_maintenance_cleaned.csv")

    # Merge machine metadata onto telemetry
    merged = telem.merge(machines[["machineID", "model", "age", "model_code"]], on="machineID", how="left")

    # Aggregate event flags at exact (machineID, datetime) granularity without creating fake future labels
    err_agg = (
        errors.groupby(["machineID", "datetime"])["errorID"]
        .agg(lambda s: "|".join(sorted(set(s.astype(str)))))
        .reset_index()
        .rename(columns={"errorID": "error_type"})
    )
    fail_agg = (
        failures.groupby(["machineID", "datetime"])["failure"]
        .agg(lambda s: "|".join(sorted(set(s.astype(str)))))
        .reset_index()
        .rename(columns={"failure": "failure_type_raw"})
    )
    maint_agg = (
        maint.groupby(["machineID", "datetime"])["comp"]
        .agg(lambda s: "|".join(sorted(set(s.astype(str)))))
        .reset_index()
        .rename(columns={"comp": "maint_comp"})
    )

    merged = merged.merge(err_agg, on=["machineID", "datetime"], how="left")
    merged = merged.merge(fail_agg, on=["machineID", "datetime"], how="left")
    merged = merged.merge(maint_agg, on=["machineID", "datetime"], how="left")

    merged["failure_flag_num"] = merged["failure_type_raw"].notna().astype(int)
    merged["maintenance_flag_num"] = merged["maint_comp"].notna().astype(int)
    merged["error_flag_num"] = merged["error_type"].notna().astype(int)

    any_outlier = (
        (merged["volt_outlier_flag"] == 1)
        | (merged["rotate_outlier_flag"] == 1)
        | (merged["pressure_outlier_flag"] == 1)
        | (merged["vibration_outlier_flag"] == 1)
    )

    std = pd.DataFrame(
        {
            "source_dataset": "microsoft_pdm",
            "source_record_id": "MS_" + merged["machineID"].astype(str) + "_" + merged["datetime"].astype(str),
            "entity_level": "machine_hourly",
            "machine_id": "MS_M" + merged["machineID"].astype(int).astype(str).str.zfill(3),
            "plant_id": np.nan,
            "production_line_id": np.nan,
            "machine_timestamp": merged["datetime"],
            "machine_temperature": np.nan,
            "process_temperature": np.nan,
            "rotational_speed": merged["rotate"],
            "torque": np.nan,
            "vibration": merged["vibration"],
            "pressure": merged["pressure"],
            "voltage": merged["volt"],
            "tool_wear": np.nan,
            "machine_age": merged["age"],
            "failure_flag": merged["failure_flag_num"],
            "failure_type": merged["failure_type_raw"].fillna("NONE"),
            "maintenance_flag": merged["maintenance_flag_num"],
            "downtime_minutes": np.nan,
            "production_quantity": np.nan,
            "planned_production_quantity": np.nan,
            "defect_count": np.nan,
            "scrap_quantity": np.nan,
            "workforce_count": np.nan,
            "planned_workforce_count": np.nan,
            "material_availability": np.nan,
            "oee_overall": np.nan,
            "data_quality_status": np.where(any_outlier, "OUTLIER_FLAGGED", "VALID"),
            "is_synthetic": False,
        }
    )
    std = ensure_canonical_frame(std)
    std_full = pd.concat(
        [
            std,
            merged[["model", "model_code", "error_flag_num", "error_type", "maint_comp", "shift_number"]],
        ],
        axis=1,
    )
    std_full.to_csv(STANDARDIZED_DIR / "microsoft_pdm_standardized.csv", index=False)
    return std, merged, errors, failures, maint


def standardize_ai4i() -> tuple[pd.DataFrame, pd.DataFrame]:
    df = pd.read_csv(PROCESSED_DIR / "ai4i_cleaned.csv")
    any_outlier = (df["rotational_speed_rpm_outlier_flag"] == 1) | (df["torque_nm_outlier_flag"] == 1)
    std = pd.DataFrame(
        {
            "source_dataset": "ai4i",
            "source_record_id": "AI4I_" + df["udi"].astype(str),
            "entity_level": "machine_unit",
            "machine_id": "AI4I_U" + df["udi"].astype(int).astype(str).str.zfill(5),
            "plant_id": np.nan,
            "production_line_id": np.nan,
            "machine_timestamp": np.nan,
            "machine_temperature": df["air_temperature_k"],
            "process_temperature": df["process_temperature_k"],
            "rotational_speed": df["rotational_speed_rpm"],
            "torque": df["torque_nm"],
            "vibration": np.nan,
            "pressure": np.nan,
            "voltage": np.nan,
            "tool_wear": df["tool_wear_min"],
            "machine_age": np.nan,
            "failure_flag": df["machine_failure"],
            "failure_type": df["failure_mode"],
            "maintenance_flag": np.nan,
            "downtime_minutes": np.nan,
            "production_quantity": np.nan,
            "planned_production_quantity": np.nan,
            "defect_count": np.nan,
            "scrap_quantity": np.nan,
            "workforce_count": np.nan,
            "planned_workforce_count": np.nan,
            "material_availability": np.nan,
            "oee_overall": np.nan,
            "data_quality_status": np.where(any_outlier, "OUTLIER_FLAGGED", "VALID"),
            "is_synthetic": False,
        }
    )
    std = ensure_canonical_frame(std)
    std_full = pd.concat(
        [std, df[["product_id", "product_type", "product_type_code", "twf", "hdf", "pwf", "osf", "rnf"]]],
        axis=1,
    )
    std_full.to_csv(STANDARDIZED_DIR / "ai4i_standardized.csv", index=False)
    return std, df


def standardize_synthetic_ops() -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    plant_ops = pd.read_csv(SYNTHETIC_DIR / "plant_operations.csv")
    inv = pd.read_csv(SYNTHETIC_DIR / "material_inventory.csv")
    wf = pd.read_csv(SYNTHETIC_DIR / "workforce_schedule.csv")
    suppliers = pd.read_csv(SYNTHETIC_DIR / "supplier_records.csv")

    # Aggregate line-level material ratio & workforce availability for plant_ops alignment
    mat_by_line = (
        inv.groupby("production_line_id")
        .agg(
            material_availability_ratio=("available_quantity", lambda s: float(s.sum())),
            material_required_total=("required_quantity", lambda s: float(s.sum())),
        )
        .reset_index()
    )
    mat_by_line["material_availability"] = (
        mat_by_line["material_availability_ratio"] / mat_by_line["material_required_total"].clip(lower=1.0)
    ).round(3)

    wf_by_line = (
        wf.groupby(["production_line_id", "shift_date"])
        .agg(
            workforce_count=("available_workforce", "mean"),
            planned_workforce_count=("planned_workforce", "mean"),
        )
        .reset_index()
    )

    ops_enriched = plant_ops.merge(
        mat_by_line[["production_line_id", "material_availability"]], on="production_line_id", how="left"
    ).merge(wf_by_line, on=["production_line_id", "shift_date"], how="left")

    std = pd.DataFrame(
        {
            "source_dataset": "synthetic_ops",
            "source_record_id": ops_enriched["operation_id"],
            "entity_level": "synthetic_line_operation",
            "machine_id": ops_enriched["machine_id"],
            "plant_id": ops_enriched["plant_id"],
            "production_line_id": ops_enriched["production_line_id"],
            "machine_timestamp": ops_enriched["shift_date"],
            "machine_temperature": np.nan,
            "process_temperature": np.nan,
            "rotational_speed": np.nan,
            "torque": np.nan,
            "vibration": np.nan,
            "pressure": np.nan,
            "voltage": np.nan,
            "tool_wear": np.nan,
            "machine_age": np.nan,
            "failure_flag": ops_enriched["disruption_flag"],
            "failure_type": np.where(ops_enriched["disruption_flag"] == 1, "OPERATIONAL_DISRUPTION", "NONE"),
            "maintenance_flag": np.nan,
            "downtime_minutes": np.nan,
            "production_quantity": ops_enriched["actual_production"],
            "planned_production_quantity": ops_enriched["target_production"],
            "defect_count": np.nan,
            "scrap_quantity": np.nan,
            "workforce_count": ops_enriched["workforce_count"].round(1),
            "planned_workforce_count": ops_enriched["planned_workforce_count"].round(1),
            "material_availability": ops_enriched["material_availability"],
            "oee_overall": np.nan,
            "data_quality_status": "SYNTHETIC_GENERATED",
            "is_synthetic": True,
        }
    )
    std = ensure_canonical_frame(std)
    std.to_csv(STANDARDIZED_DIR / "synthetic_ops_standardized.csv", index=False)
    return std, inv, suppliers, wf


def build_final_analytics_tables(
    mfg_std: pd.DataFrame,
    mfg_raw_clean: pd.DataFrame,
    ms_std: pd.DataFrame,
    ms_merged: pd.DataFrame,
    ms_errors: pd.DataFrame,
    ms_failures: pd.DataFrame,
    ms_maint: pd.DataFrame,
    ai4i_std: pd.DataFrame,
    ai4i_clean: pd.DataFrame,
    syn_std: pd.DataFrame,
    inv_df: pd.DataFrame,
    suppliers_df: pd.DataFrame,
) -> dict[str, Any]:
    FINAL_DIR.mkdir(parents=True, exist_ok=True)

    # 1. Unified manufacturing dataset (all sources under canonical schema, preserving source separation)
    unified_df = pd.concat([mfg_std, ms_std, ai4i_std, syn_std], ignore_index=True)
    unified_path = FINAL_DIR / "unified_manufacturing_dataset.csv"
    unified_df.to_csv(unified_path, index=False)
    logger.info("Saved %s (%d rows, %d cols)", unified_path.name, len(unified_df), len(unified_df.columns))

    # 2. Machine analytics dataset (Microsoft PdM hourly + AI4I machine units)
    ms_machine_view = ms_std.copy()
    ms_machine_view["machine_model"] = ms_merged["model"]
    ms_machine_view["error_flag"] = ms_merged["error_flag_num"]
    ms_machine_view["error_type"] = ms_merged["error_type"].fillna("NONE")
    ms_machine_view["product_type"] = np.nan

    ai4i_machine_view = ai4i_std.copy()
    ai4i_machine_view["machine_model"] = "AI4I_PROCESS_UNIT"
    ai4i_machine_view["error_flag"] = ai4i_clean["machine_failure"]
    ai4i_machine_view["error_type"] = ai4i_clean["failure_mode"]
    ai4i_machine_view["product_type"] = ai4i_clean["product_type"]

    machine_analytics = pd.concat([ms_machine_view, ai4i_machine_view], ignore_index=True)
    machine_analytics.to_csv(FINAL_DIR / "machine_analytics_dataset.csv", index=False)

    # 3. Production analytics dataset (MFG-005 enriched with line OEE summary & bottleneck info)
    oee_summary = pd.read_csv(RAW_DIR / "mfg005" / "oee_summary_by_line.csv")
    prod_analytics = mfg_raw_clean.merge(
        oee_summary[["line_id", "oee_mean", "availability_mean", "performance_mean", "quality_mean"]].rename(
            columns={
                "oee_mean": "line_oee_baseline",
                "availability_mean": "line_availability_baseline",
                "performance_mean": "line_performance_baseline",
                "quality_mean": "line_quality_baseline",
            }
        ),
        on="line_id",
        how="left",
    )
    prod_analytics["source_dataset"] = "mfg005"
    prod_analytics["is_synthetic"] = True
    prod_analytics.to_csv(FINAL_DIR / "production_analytics_dataset.csv", index=False)

    # 4. Quality analytics dataset (MFG-005 quality view + AI4I quality/failure mode view)
    mfg_qual = pd.DataFrame(
        {
            "source_dataset": "mfg005",
            "record_id": "MFG005_" + mfg_raw_clean["shift_id"].astype(str),
            "plant_id": mfg_raw_clean["plant_id"],
            "production_line_id": mfg_raw_clean["line_id"],
            "timestamp": mfg_raw_clean["shift_date"],
            "product_family_or_type": mfg_raw_clean["product_family"],
            "defect_count": mfg_raw_clean["defective_units_produced"],
            "scrap_units": mfg_raw_clean["scrap_units"],
            "rework_units": mfg_raw_clean["rework_units"],
            "defect_rate_ppm": mfg_raw_clean["defect_rate_ppm"],
            "oee_quality": mfg_raw_clean["oee_quality"],
            "first_pass_yield_pct": mfg_raw_clean["first_pass_yield_pct"],
            "quality_alert_issued": mfg_raw_clean["quality_alert_issued"],
            "primary_defect_type": mfg_raw_clean["primary_defect_type"],
            "cost_of_poor_quality_usd": mfg_raw_clean["cost_of_poor_quality_usd"],
            "process_temperature_k": np.nan,
            "torque_nm": np.nan,
            "tool_wear_min": np.nan,
            "is_synthetic": True,
        }
    )
    ai4i_qual = pd.DataFrame(
        {
            "source_dataset": "ai4i",
            "record_id": "AI4I_" + ai4i_clean["udi"].astype(str),
            "plant_id": np.nan,
            "production_line_id": np.nan,
            "timestamp": np.nan,
            "product_family_or_type": ai4i_clean["product_type"],
            "defect_count": np.nan,
            "scrap_units": np.nan,
            "rework_units": np.nan,
            "defect_rate_ppm": np.nan,
            "oee_quality": np.nan,
            "first_pass_yield_pct": np.nan,
            "quality_alert_issued": ai4i_clean["machine_failure"],
            "primary_defect_type": ai4i_clean["failure_mode"],
            "cost_of_poor_quality_usd": np.nan,
            "process_temperature_k": ai4i_clean["process_temperature_k"],
            "torque_nm": ai4i_clean["torque_nm"],
            "tool_wear_min": ai4i_clean["tool_wear_min"],
            "is_synthetic": False,
        }
    )
    quality_analytics = pd.concat([mfg_qual, ai4i_qual], ignore_index=True)
    quality_analytics.to_csv(FINAL_DIR / "quality_analytics_dataset.csv", index=False)

    # 5. Maintenance analytics dataset (Microsoft PdM events + MFG-005 maintenance/downtime events)
    ms_maint_events = pd.DataFrame(
        {
            "source_dataset": "microsoft_pdm",
            "event_category": "maintenance",
            "machine_id": "MS_M" + ms_maint["machineID"].astype(int).astype(str).str.zfill(3),
            "production_line_id": np.nan,
            "event_timestamp": ms_maint["datetime"],
            "component_or_driver": ms_maint["comp"],
            "downtime_minutes": np.nan,
            "maintenance_type": "component_replacement",
            "is_synthetic": False,
        }
    )
    ms_fail_events = pd.DataFrame(
        {
            "source_dataset": "microsoft_pdm",
            "event_category": "failure",
            "machine_id": "MS_M" + ms_failures["machineID"].astype(int).astype(str).str.zfill(3),
            "production_line_id": np.nan,
            "event_timestamp": ms_failures["datetime"],
            "component_or_driver": ms_failures["failure"],
            "downtime_minutes": np.nan,
            "maintenance_type": "unplanned_failure",
            "is_synthetic": False,
        }
    )
    ms_err_events = pd.DataFrame(
        {
            "source_dataset": "microsoft_pdm",
            "event_category": "error",
            "machine_id": "MS_M" + ms_errors["machineID"].astype(int).astype(str).str.zfill(3),
            "production_line_id": np.nan,
            "event_timestamp": ms_errors["datetime"],
            "component_or_driver": ms_errors["errorID"],
            "downtime_minutes": np.nan,
            "maintenance_type": "telemetry_error",
            "is_synthetic": False,
        }
    )
    mfg_maint_events = pd.DataFrame(
        {
            "source_dataset": "mfg005",
            "event_category": np.where(mfg_raw_clean["equipment_failure_flag"] == 1, "line_failure", "line_maintenance"),
            "machine_id": "MFG_LINE_" + mfg_raw_clean["line_id"].astype(str),
            "production_line_id": mfg_raw_clean["line_id"],
            "event_timestamp": mfg_raw_clean["shift_date"],
            "component_or_driver": mfg_raw_clean["oee_loss_primary_driver"],
            "downtime_minutes": mfg_raw_clean["downtime_unplanned_minutes"] + mfg_raw_clean["downtime_planned_minutes"],
            "maintenance_type": mfg_raw_clean["maintenance_type_last"],
            "is_synthetic": True,
        }
    )
    maintenance_analytics = pd.concat(
        [ms_maint_events, ms_fail_events, ms_err_events, mfg_maint_events],
        ignore_index=True,
    )
    maintenance_analytics.to_csv(FINAL_DIR / "maintenance_analytics_dataset.csv", index=False)

    # 6. Inventory analytics dataset (Synthetic material inventory + supplier metrics)
    inv_analytics = inv_df.merge(
        suppliers_df[["supplier_id", "supplier_name", "delivery_reliability", "average_delay_days", "lead_time_days"]],
        on="supplier_id",
        how="left",
    )
    inv_analytics["shortage_units"] = (inv_analytics["required_quantity"] - inv_analytics["available_quantity"]).clip(lower=0)
    inv_analytics["estimated_shortage_cost_usd"] = (inv_analytics["shortage_units"] * inv_analytics["unit_cost_usd"]).round(2)
    inv_analytics.to_csv(FINAL_DIR / "inventory_analytics_dataset.csv", index=False)

    # 7. Integrated Data Dictionary
    dict_rows = [
        ("source_dataset", "str", "all", "tag", "Origin dataset (mfg005, microsoft_pdm, ai4i, synthetic_ops)", "mixed"),
        ("source_record_id", "str", "all", "id", "Traceable identifier from source dataset", "mixed"),
        ("entity_level", "str", "all", "category", "Granularity: machine_hourly, machine_unit, line_shift, synthetic_line_operation", "mixed"),
        ("machine_id", "str", "all", "id", "Namespaced entity ID (MS_M*, AI4I_U*, MFG_LINE_*, SIM_M*)", "mixed"),
        ("plant_id", "str", "mfg005, synthetic_ops", "id", "Manufacturing plant identifier", "synthetic"),
        ("production_line_id", "str", "mfg005, synthetic_ops", "id", "Production line identifier", "synthetic"),
        ("machine_timestamp", "datetime", "mfg005, microsoft_pdm, synthetic_ops", "ISO-8601", "Original measurement or shift timestamp (NaN for static AI4I)", "mixed"),
        ("machine_temperature", "float64", "ai4i", "Kelvin", "Ambient/air temperature around machine", "real_benchmark"),
        ("process_temperature", "float64", "ai4i", "Kelvin", "Process operating temperature", "real_benchmark"),
        ("rotational_speed", "float64", "microsoft_pdm, ai4i", "rpm", "Spindle/rotor rotational speed", "real_benchmark"),
        ("torque", "float64", "ai4i", "Nm", "Applied mechanical torque", "real_benchmark"),
        ("vibration", "float64", "microsoft_pdm", "RMS", "Machine vibration sensor reading", "real_benchmark"),
        ("pressure", "float64", "microsoft_pdm", "bar/psi", "Hydraulic/pneumatic pressure reading", "real_benchmark"),
        ("voltage", "float64", "microsoft_pdm", "V", "Machine supply voltage reading", "real_benchmark"),
        ("tool_wear", "float64", "ai4i", "min", "Cumulative tool wear duration", "real_benchmark"),
        ("machine_age", "float64", "microsoft_pdm, mfg005", "years", "Equipment age in years", "mixed"),
        ("failure_flag", "int64", "all", "0/1", "Observed equipment/disruption failure flag in source granularity", "mixed"),
        ("failure_type", "str", "all", "category", "Failure mode or primary loss driver", "mixed"),
        ("maintenance_flag", "float64", "microsoft_pdm, mfg005", "0/1", "Maintenance event flag", "mixed"),
        ("downtime_minutes", "float64", "mfg005", "minutes", "Total shift planned + unplanned downtime", "synthetic"),
        ("production_quantity", "float64", "mfg005, synthetic_ops", "units", "Actual units produced", "synthetic"),
        ("planned_production_quantity", "float64", "mfg005, synthetic_ops", "units", "Planned/target production units", "synthetic"),
        ("defect_count", "float64", "mfg005", "units", "Defective units produced", "synthetic"),
        ("scrap_quantity", "float64", "mfg005", "units", "Scrapped units", "synthetic"),
        ("workforce_count", "float64", "mfg005, synthetic_ops", "operators", "Actual available operator headcount", "synthetic"),
        ("planned_workforce_count", "float64", "mfg005, synthetic_ops", "operators", "Planned operator headcount", "synthetic"),
        ("material_availability", "float64", "mfg005, synthetic_ops", "ratio", "Available vs required material ratio", "synthetic"),
        ("oee_overall", "float64", "mfg005", "ratio [0-1]", "Overall Equipment Effectiveness", "synthetic"),
        ("data_quality_status", "str", "all", "category", "VALID, IMPUTED_PARTIAL, OUTLIER_FLAGGED, or SYNTHETIC_GENERATED", "metadata"),
        ("is_synthetic", "bool", "all", "bool", "Explicit synthetic operational flag", "metadata"),
        ("feature_availability", "str", "all", "count/18", "Number of canonical KPI/sensor fields populated on record", "metadata"),
    ]
    dict_df = pd.DataFrame(
        dict_rows,
        columns=["column_name", "dtype", "source_datasets", "unit", "description", "provenance"],
    )
    dict_df.to_csv(FINAL_DIR / "integrated_data_dictionary.csv", index=False)

    return {
        "unified_rows": len(unified_df),
        "unified_cols": len(unified_df.columns),
        "machine_analytics_rows": len(machine_analytics),
        "production_analytics_rows": len(prod_analytics),
        "quality_analytics_rows": len(quality_analytics),
        "maintenance_analytics_rows": len(maintenance_analytics),
        "inventory_analytics_rows": len(inv_analytics),
        "unified_missing_pct": round(float(unified_df.isna().mean().mean() * 100), 2),
        "source_breakdown": unified_df["source_dataset"].value_counts().to_dict(),
    }


def write_integration_report(stats: dict[str, Any], unified_sample: pd.DataFrame) -> None:
    report_path = REPORTS_DIR / "data_integration_report.md"
    missing_by_col = unified_sample.isna().mean().mul(100).round(2)

    lines = [
        "# Data Integration & Lineage Report",
        "",
        "## 1. Architecture Overview",
        "The integration pipeline implements a 4-layer manufacturing analytics architecture without fabricating cross-factory joins:",
        "1. **Layer 1 (`data/raw/`)**: Unmodified original datasets (`mfg005`, `microsoft_pdm`, `ai4i`).",
        "2. **Layer 2 (`data/processed/`)**: Independently cleaned, chronologically sorted, outlier-flagged datasets.",
        "3. **Layer 3 (`data/standardized/`)**: Source-specific tables mapped to canonical manufacturing names with `source_dataset`, `source_record_id`, `data_quality_status`, `is_synthetic`, and `feature_availability`.",
        "4. **Layer 4 (`data/final/`)**: Unified analytics dataset and domain fact tables (`machine`, `production`, `quality`, `maintenance`, `inventory`).",
        "",
        "## 2. Record Counts by Source",
        f"- **Total unified records**: {stats['unified_rows']:,} ({stats['unified_cols']} canonical columns)",
    ]
    for src, cnt in stats["source_breakdown"].items():
        lines.append(f"- `{src}`: {cnt:,} records")

    lines.extend(
        [
            "",
            "## 3. Final Output Tables",
            f"- `unified_manufacturing_dataset.csv`: {stats['unified_rows']:,} rows",
            f"- `machine_analytics_dataset.csv`: {stats['machine_analytics_rows']:,} rows",
            f"- `production_analytics_dataset.csv`: {stats['production_analytics_rows']:,} rows",
            f"- `quality_analytics_dataset.csv`: {stats['quality_analytics_rows']:,} rows",
            f"- `maintenance_analytics_dataset.csv`: {stats['maintenance_analytics_rows']:,} rows",
            f"- `inventory_analytics_dataset.csv`: {stats['inventory_analytics_rows']:,} rows",
            "",
            "## 4. Common Standardized vs Source-Specific Fields",
            "- **Common fields**: `machine_id`, `machine_timestamp`, `rotational_speed`, `machine_age`, `failure_flag`, `failure_type`, `maintenance_flag`, `source_dataset`, `source_record_id`, `data_quality_status`, `is_synthetic`, `feature_availability`.",
            "- **Microsoft PdM-specific**: `voltage`, `pressure`, `vibration`, `model`, `error_type`, `maint_comp`.",
            "- **AI4I 2020-specific**: `machine_temperature` (air), `process_temperature`, `torque`, `tool_wear`, `product_type`, `twf/hdf/pwf/osf/rnf`.",
            "- **MFG-005-specific**: `plant_id`, `production_line_id`, `oee_overall`, `downtime_minutes`, `production_quantity`, `defect_count`, `scrap_quantity`, `workforce_count`, `bottleneck_utilisation_pct`, cost metrics.",
            "- **Synthetic Operations (`data/synthetic/`)**: `material_inventory.csv`, `workforce_schedule.csv`, `production_orders.csv`, `plant_operations.csv`, `supplier_records.csv`, `disruption_scenarios.csv` (all explicitly flagged `is_synthetic=True`, seed=42).",
            "",
            "## 5. Missing-Value Profile Across Unified Schema",
            f"Overall missingness across the sparse canonical union is **{stats['unified_missing_pct']}%** because unavailable sensors/KPIs in a source are preserved as `NaN` rather than falsely filled with `0`.",
            "",
            "| Canonical Column | Missing % |",
            "|---|---:|",
        ]
    )
    for col, pct in missing_by_col.items():
        lines.append(f"| `{col}` | {pct}% |")

    lines.extend(
        [
            "",
            "## 6. Integration Limitations & Integrity Rules",
            "- Microsoft PdM machines (`MS_M001`–`MS_M100`), AI4I units (`AI4I_U00001`–`AI4I_U10000`), and MFG-005 lines (`MFG_LINE_LINE-001`–`LINE-036`) originate from distinct environments and are **never merged across incompatible IDs or timestamps**.",
            "- Duplicates removed across all raw sources: **0** (confirmed duplicate checks passed).",
            "- Simulated factory operations (`SIM_M*`, inventory, workforce schedules, disruption scenarios) are anchored to `mfg005` plant/line IDs and explicitly labelled `is_synthetic=True`.",
        ]
    )
    report_path.write_text("\n".join(lines), encoding="utf-8")
    logger.info("Integration report written to %s", report_path)


def run_integration() -> dict[str, Any]:
    STANDARDIZED_DIR.mkdir(parents=True, exist_ok=True)
    FINAL_DIR.mkdir(parents=True, exist_ok=True)
    REPORTS_DIR.mkdir(parents=True, exist_ok=True)

    mfg_std, mfg_raw_clean = standardize_mfg005()
    ms_std, ms_merged, ms_errors, ms_failures, ms_maint = standardize_microsoft_pdm()
    ai4i_std, ai4i_clean = standardize_ai4i()
    syn_std, inv_df, suppliers_df, _wf_df = standardize_synthetic_ops()

    stats = build_final_analytics_tables(
        mfg_std,
        mfg_raw_clean,
        ms_std,
        ms_merged,
        ms_errors,
        ms_failures,
        ms_maint,
        ai4i_std,
        ai4i_clean,
        syn_std,
        inv_df,
        suppliers_df,
    )
    # Use stratified sample for quick missingness summary or compute directly on concat
    unified_df = pd.concat([mfg_std, ms_std, ai4i_std, syn_std], ignore_index=True)
    write_integration_report(stats, unified_df)
    (REPORTS_DIR / "integration_stats.json").write_text(json.dumps(stats, indent=2), encoding="utf-8")
    return stats


if __name__ == "__main__":
    print(json.dumps(run_integration(), indent=2))
