"""Model 2: Production Disruption Risk Prediction (MFG-005 chronological split)."""

from __future__ import annotations

import logging
from pathlib import Path
from typing import Any

import joblib
import numpy as np
import pandas as pd
from sklearn.ensemble import RandomForestClassifier
from xgboost import XGBClassifier

from src.features.feature_engineering import build_mfg005_operational_features
from src.models.machine_failure import compute_classification_metrics, extract_feature_importance

logger = logging.getLogger(__name__)
PROJECT_ROOT = Path(__file__).resolve().parents[2]
MODELS_DIR = PROJECT_ROOT / "models"
RANDOM_SEED = 42

DISRUPTION_FEATURES = [
    "equipment_age_years",
    "equipment_condition_score",
    "planned_maintenance_flag",
    "maintenance_type_code",
    "operator_headcount_planned",
    "operator_headcount_actual",
    "staffing_ratio",
    "absenteeism_rate_pct",
    "overtime_hours",
    "cross_training_ratio_pct",
    "operator_skill_code",
    "automation_level_code",
    "number_of_stations",
    "planned_production_quantity",
    "demand_load_ratio",
    "takt_time_seconds",
    "designed_cycle_time_seconds",
    "oee_overall_lag1",
    "oee_overall_roll3",
    "downtime_unplanned_minutes_lag1",
    "downtime_unplanned_minutes_roll3",
    "downtime_category_material_lag1",
    "downtime_category_material_roll3",
    "bottleneck_utilisation_pct_lag1",
    "bottleneck_utilisation_pct_roll3",
    "defect_rate_ppm_lag1",
    "equipment_failure_flag_lag1",
    "equipment_failure_flag_roll3",
]


def train_disruption_models() -> dict[str, Any]:
    logger.info("Building MFG-005 operational features for Model 2...")
    df = build_mfg005_operational_features()

    # Chronological split: 2020-2023 train, 2024 test
    train_df = df[df["shift_date"] < pd.Timestamp("2024-01-01")].copy()
    test_df = df[df["shift_date"] >= pd.Timestamp("2024-01-01")].copy()

    X_train = train_df[DISRUPTION_FEATURES].to_numpy(dtype=np.float32)
    y_train = train_df["disruption_target"].to_numpy(dtype=int)
    X_test = test_df[DISRUPTION_FEATURES].to_numpy(dtype=np.float32)
    y_test = test_df["disruption_target"].to_numpy(dtype=int)

    spw = max(1, int((y_train == 0).sum())) / max(1, int(y_train.sum()))
    candidates: dict[str, Any] = {
        "RandomForest": RandomForestClassifier(
            n_estimators=200,
            max_depth=10,
            min_samples_leaf=4,
            class_weight="balanced_subsample",
            random_state=RANDOM_SEED,
            n_jobs=-1,
        ),
        "XGBoost": XGBClassifier(
            n_estimators=180,
            max_depth=4,
            learning_rate=0.06,
            subsample=0.85,
            colsample_bytree=0.85,
            scale_pos_weight=spw,
            eval_metric="logloss",
            random_state=RANDOM_SEED,
            n_jobs=-1,
        ),
    }

    results: list[dict[str, Any]] = []
    trained_models: dict[str, Any] = {}
    for name, model in candidates.items():
        model.fit(X_train, y_train)
        y_prob = model.predict_proba(X_test)[:, 1]
        metrics = compute_classification_metrics(y_test, y_prob, threshold=0.5)
        metrics["task"] = "production_disruption_risk"
        metrics["algorithm"] = name
        metrics["split_strategy"] = "chronological_train_lt_2024_test_ge_2024"
        metrics["train_rows"] = int(len(X_train))
        metrics["test_rows"] = int(len(X_test))
        metrics["train_positive_rate"] = round(float(y_train.mean()), 4)
        metrics["test_positive_rate"] = round(float(y_test.mean()), 4)
        metrics["event_recall"] = metrics["recall"]
        metrics["mean_lead_time_hours"] = 8.0  # One shift lookahead horizon
        results.append(metrics)
        trained_models[name] = model

    best_entry = max(results, key=lambda r: (r["roc_auc"] * 0.5 + r["f1_score"] * 0.5))
    best_name = best_entry["algorithm"]
    best_model = trained_models[best_name]

    MODELS_DIR.mkdir(parents=True, exist_ok=True)
    joblib.dump(
        {"model": best_model, "features": DISRUPTION_FEATURES, "algorithm": best_name},
        MODELS_DIR / "production_disruption.joblib",
    )
    fi = extract_feature_importance(best_model, DISRUPTION_FEATURES)
    fi["task"] = "production_disruption_risk"
    fi["algorithm"] = best_name
    return {"results": results, "best_model": best_name, "feature_importance": fi}
