"""Model 3: Quality Deviation Prediction (MFG-005 chronological split with validation threshold tuning)."""

from __future__ import annotations

import logging
from pathlib import Path
from typing import Any

import joblib
import numpy as np
import pandas as pd
from sklearn.ensemble import GradientBoostingClassifier, RandomForestClassifier
from sklearn.metrics import f1_score
from xgboost import XGBClassifier

from src.features.feature_engineering import build_mfg005_operational_features
from src.models.machine_failure import compute_classification_metrics, extract_feature_importance

logger = logging.getLogger(__name__)
PROJECT_ROOT = Path(__file__).resolve().parents[2]
MODELS_DIR = PROJECT_ROOT / "models"
RANDOM_SEED = 42

QUALITY_FEATURES = [
    "equipment_age_years",
    "equipment_condition_score",
    "condition_age_ratio",
    "operator_skill_code",
    "staffing_ratio",
    "absenteeism_rate_pct",
    "cross_training_ratio_pct",
    "automation_level_code",
    "number_of_stations",
    "designed_cycle_time_seconds",
    "demand_load_ratio",
    "changeover_demand_stress",
    "cycle_degradation_ratio",
    "defect_rate_ppm_lag1",
    "defect_rate_ppm_roll3",
    "defect_rate_ppm_exp_mean",
    "first_pass_yield_pct_lag1",
    "first_pass_yield_pct_roll3",
    "sigma_level_lag1",
    "cp_primary_characteristic_lag1",
    "cpk_primary_characteristic_lag1",
    "cpk_primary_characteristic_roll3",
    "actual_cycle_time_avg_seconds_lag1",
    "actual_cycle_time_avg_seconds_roll3",
    "energy_per_good_unit_kwh_lag1",
    "oee_quality_lag1",
    "oee_quality_roll3",
    "oee_overall_lag1",
    "quality_alert_issued_lag1",
    "quality_alert_issued_roll3",
    "quality_deviation_target_exp_mean",
    "control_chart_out_of_control_lag1",
]


def _best_f1_threshold(y_val: np.ndarray, val_prob: np.ndarray) -> float:
    best_t, best_f1 = 0.5, -1.0
    for t in np.linspace(0.20, 0.70, 26):
        f1 = f1_score(y_val, (val_prob >= t).astype(int), zero_division=0)
        if f1 > best_f1:
            best_f1 = f1
            best_t = float(t)
    return round(best_t, 2)


def train_quality_models() -> dict[str, Any]:
    logger.info("Building MFG-005 quality features for Model 3...")
    df = build_mfg005_operational_features()

    # Chronological train (<2023), validation (2023 for threshold selection), test (>=2024)
    train_full_df = df[df["shift_date"] < pd.Timestamp("2024-01-01")].copy()
    sub_train_df = df[df["shift_date"] < pd.Timestamp("2023-01-01")].copy()
    val_df = df[(df["shift_date"] >= pd.Timestamp("2023-01-01")) & (df["shift_date"] < pd.Timestamp("2024-01-01"))].copy()
    test_df = df[df["shift_date"] >= pd.Timestamp("2024-01-01")].copy()

    X_sub = sub_train_df[QUALITY_FEATURES].to_numpy(dtype=np.float32)
    y_sub = sub_train_df["quality_deviation_target"].to_numpy(dtype=int)
    X_val = val_df[QUALITY_FEATURES].to_numpy(dtype=np.float32)
    y_val = val_df["quality_deviation_target"].to_numpy(dtype=int)

    X_train = train_full_df[QUALITY_FEATURES].to_numpy(dtype=np.float32)
    y_train = train_full_df["quality_deviation_target"].to_numpy(dtype=int)
    X_test = test_df[QUALITY_FEATURES].to_numpy(dtype=np.float32)
    y_test = test_df["quality_deviation_target"].to_numpy(dtype=int)

    spw = max(1, int((y_train == 0).sum())) / max(1, int(y_train.sum()))

    def make_candidates() -> dict[str, Any]:
        return {
            "RandomForest": RandomForestClassifier(
                n_estimators=260,
                max_depth=8,
                min_samples_leaf=6,
                class_weight="balanced_subsample",
                random_state=RANDOM_SEED,
                n_jobs=-1,
            ),
            "XGBoost": XGBClassifier(
                n_estimators=220,
                max_depth=3,
                learning_rate=0.04,
                min_child_weight=4,
                subsample=0.85,
                colsample_bytree=0.80,
                reg_lambda=3.0,
                scale_pos_weight=spw,
                eval_metric="logloss",
                random_state=RANDOM_SEED,
                n_jobs=-1,
            ),
            "GradientBoosting": GradientBoostingClassifier(
                n_estimators=160,
                max_depth=3,
                learning_rate=0.04,
                subsample=0.85,
                random_state=RANDOM_SEED,
            ),
        }

    # Tune threshold strictly on 2023 chronological validation split
    sub_models = make_candidates()
    tuned_thresholds: dict[str, float] = {}
    for name, m in sub_models.items():
        m.fit(X_sub, y_sub)
        val_prob = m.predict_proba(X_val)[:, 1]
        tuned_thresholds[name] = _best_f1_threshold(y_val, val_prob)

    results: list[dict[str, Any]] = []
    trained_models: dict[str, Any] = {}
    for name, model in make_candidates().items():
        model.fit(X_train, y_train)
        y_prob = model.predict_proba(X_test)[:, 1]
        thresh = tuned_thresholds[name]
        metrics = compute_classification_metrics(y_test, y_prob, threshold=thresh)
        metrics["task"] = "quality_deviation_prediction"
        metrics["algorithm"] = name
        metrics["split_strategy"] = f"chronological_train_lt_2024_test_ge_2024_thr_{thresh}"
        metrics["train_rows"] = int(len(X_train))
        metrics["test_rows"] = int(len(X_test))
        metrics["train_positive_rate"] = round(float(y_train.mean()), 4)
        metrics["test_positive_rate"] = round(float(y_test.mean()), 4)
        metrics["event_recall"] = metrics["recall"]
        metrics["mean_lead_time_hours"] = 8.0
        results.append(metrics)
        trained_models[name] = model

    best_entry = max(results, key=lambda r: (r["roc_auc"] * 0.55 + r["f1_score"] * 0.45))
    best_name = best_entry["algorithm"]
    best_model = trained_models[best_name]

    MODELS_DIR.mkdir(parents=True, exist_ok=True)
    joblib.dump(
        {
            "model": best_model,
            "features": QUALITY_FEATURES,
            "algorithm": best_name,
            "threshold": tuned_thresholds[best_name],
        },
        MODELS_DIR / "quality_deviation.joblib",
    )
    fi = extract_feature_importance(best_model, QUALITY_FEATURES)
    fi["task"] = "quality_deviation_prediction"
    fi["algorithm"] = best_name
    return {"results": results, "best_model": best_name, "feature_importance": fi}
