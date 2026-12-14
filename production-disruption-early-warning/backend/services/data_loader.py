"""Cached data and model artifact loader for fast API serving."""

from __future__ import annotations

import logging
from functools import lru_cache
from pathlib import Path
from typing import Any

import joblib
import numpy as np
import pandas as pd

from backend.config import settings
from src.features.feature_engineering import build_ai4i_features, build_mfg005_operational_features

logger = logging.getLogger(__name__)


class DataStore:
    def __init__(self) -> None:
        self.data_dir: Path = settings.data_dir
        self.models_dir: Path = settings.models_dir
        self.loaded: bool = False

        self.mfg_ops: pd.DataFrame = pd.DataFrame()
        self.oee_summary: pd.DataFrame = pd.DataFrame()
        self.bottlenecks: pd.DataFrame = pd.DataFrame()
        self.downtime_pareto: pd.DataFrame = pd.DataFrame()

        self.ms_machines: pd.DataFrame = pd.DataFrame()
        self.ms_telemetry_recent: pd.DataFrame = pd.DataFrame()
        self.ms_latest_features: pd.DataFrame = pd.DataFrame()
        self.ms_errors: pd.DataFrame = pd.DataFrame()
        self.ms_failures: pd.DataFrame = pd.DataFrame()
        self.ms_maint: pd.DataFrame = pd.DataFrame()

        self.ai4i_features: pd.DataFrame = pd.DataFrame()

        self.inventory: pd.DataFrame = pd.DataFrame()
        self.suppliers: pd.DataFrame = pd.DataFrame()
        self.workforce: pd.DataFrame = pd.DataFrame()
        self.orders: pd.DataFrame = pd.DataFrame()
        self.plant_ops: pd.DataFrame = pd.DataFrame()
        self.scenarios: pd.DataFrame = pd.DataFrame()

        self.models: dict[str, dict[str, Any]] = {}
        self.model_comparison: pd.DataFrame = pd.DataFrame()
        self.feature_importance: pd.DataFrame = pd.DataFrame()

    def load_all(self) -> None:
        if self.loaded:
            return
        logger.info("Loading datasets and trained ML artifacts into DataStore...")

        # 1. MFG-005
        self.mfg_ops = build_mfg005_operational_features()
        self.oee_summary = pd.read_csv(self.data_dir / "raw" / "mfg005" / "oee_summary_by_line.csv")
        self.bottlenecks = pd.read_csv(self.data_dir / "raw" / "mfg005" / "bottleneck_analysis_report.csv")
        self.downtime_pareto = pd.read_csv(self.data_dir / "raw" / "mfg005" / "downtime_pareto.csv")

        # 2. Microsoft PdM (keep last 120h per machine for fast rolling features & charts)
        self.ms_machines = pd.read_csv(self.data_dir / "processed" / "microsoft_machines_cleaned.csv")
        self.ms_errors = pd.read_csv(self.data_dir / "processed" / "microsoft_errors_cleaned.csv")
        self.ms_failures = pd.read_csv(self.data_dir / "processed" / "microsoft_failures_cleaned.csv")
        self.ms_maint = pd.read_csv(self.data_dir / "processed" / "microsoft_maintenance_cleaned.csv")

        telem = pd.read_csv(
            self.data_dir / "processed" / "microsoft_telemetry_cleaned.csv",
            usecols=["datetime", "machineID", "volt", "rotate", "pressure", "vibration"],
        )
        telem["datetime"] = pd.to_datetime(telem["datetime"])
        telem = telem.sort_values(["machineID", "datetime"])
        recent = telem.groupby("machineID", sort=False).tail(120).copy().reset_index(drop=True)

        # Compute causal rolling features on the 120h window per machine
        g = recent.groupby("machineID", sort=False)
        for col in ["volt", "rotate", "pressure", "vibration"]:
            recent[f"{col}_mean_6h"] = g[col].transform(lambda s: s.rolling(6, min_periods=1).mean())
            recent[f"{col}_std_6h"] = g[col].transform(lambda s: s.rolling(6, min_periods=1).std()).fillna(0.0)
            recent[f"{col}_mean_24h"] = g[col].transform(lambda s: s.rolling(24, min_periods=1).mean())
            recent[f"{col}_std_24h"] = g[col].transform(lambda s: s.rolling(24, min_periods=1).std()).fillna(0.0)
            recent[f"{col}_delta_24h"] = recent[col] - recent[f"{col}_mean_24h"]

        # Error counts & last maintenance
        err_dt = self.ms_errors.copy()
        err_dt["datetime"] = pd.to_datetime(err_dt["datetime"])
        err_hourly = err_dt.groupby(["machineID", "datetime"]).size().reset_index(name="error_event_count")
        recent = recent.merge(err_hourly, on=["machineID", "datetime"], how="left")
        recent["error_event_count"] = recent["error_event_count"].fillna(0.0)
        recent["error_count_24h"] = (
            recent.groupby("machineID", sort=False)["error_event_count"].transform(lambda s: s.rolling(24, min_periods=1).sum())
        )
        recent["error_count_48h"] = (
            recent.groupby("machineID", sort=False)["error_event_count"].transform(lambda s: s.rolling(48, min_periods=1).sum())
        )

        maint_dt = self.ms_maint[["machineID", "datetime"]].drop_duplicates().copy()
        maint_dt["datetime"] = pd.to_datetime(maint_dt["datetime"])
        maint_dt["last_maint_time"] = maint_dt["datetime"]
        recent = pd.merge_asof(
            recent.sort_values("datetime"),
            maint_dt.sort_values("datetime"),
            on="datetime",
            by="machineID",
            direction="backward",
        )
        recent["hours_since_last_maint"] = (
            (recent["datetime"] - recent["last_maint_time"]).dt.total_seconds() / 3600.0
        ).fillna(720.0)
        recent = recent.drop(columns=["last_maint_time"])
        recent = recent.merge(self.ms_machines[["machineID", "model", "age", "model_code"]], on="machineID", how="left")
        recent["machine_id"] = "MS_M" + recent["machineID"].astype(int).astype(str).str.zfill(3)
        self.ms_telemetry_recent = recent.sort_values(["machineID", "datetime"]).reset_index(drop=True)
        self.ms_latest_features = self.ms_telemetry_recent.groupby("machineID", sort=False).tail(1).reset_index(drop=True)

        # 3. AI4I
        self.ai4i_features = build_ai4i_features()

        # 4. Synthetic Operational Tables
        self.inventory = pd.read_csv(self.data_dir / "final" / "inventory_analytics_dataset.csv")
        self.suppliers = pd.read_csv(self.data_dir / "synthetic" / "supplier_records.csv")
        self.workforce = pd.read_csv(self.data_dir / "synthetic" / "workforce_schedule.csv")
        self.orders = pd.read_csv(self.data_dir / "synthetic" / "production_orders.csv")
        self.plant_ops = pd.read_csv(self.data_dir / "synthetic" / "plant_operations.csv")
        self.scenarios = pd.read_csv(self.data_dir / "synthetic" / "disruption_scenarios.csv")

        # 5. Trained Models
        model_files = {
            "machine_failure_microsoft": self.models_dir / "machine_failure_microsoft.joblib",
            "machine_failure_ai4i": self.models_dir / "machine_failure_ai4i.joblib",
            "production_disruption": self.models_dir / "production_disruption.joblib",
            "quality_deviation": self.models_dir / "quality_deviation.joblib",
            "anomaly_detector": self.models_dir / "anomaly_detector.joblib",
        }
        for key, path in model_files.items():
            if path.exists():
                self.models[key] = joblib.load(path)
                logger.info("Loaded model artifact: %s (%s)", key, self.models[key].get("algorithm"))
            else:
                logger.warning("Model artifact not found: %s", path)

        comp_path = self.models_dir / "model_comparison.csv"
        if comp_path.exists():
            self.model_comparison = pd.read_csv(comp_path)
        fi_path = self.models_dir / "feature_importance.csv"
        if fi_path.exists():
            self.feature_importance = pd.read_csv(fi_path)

        self.loaded = True
        logger.info("DataStore ready.")


@lru_cache(maxsize=1)
def get_datastore() -> DataStore:
    ds = DataStore()
    ds.load_all()
    return ds
