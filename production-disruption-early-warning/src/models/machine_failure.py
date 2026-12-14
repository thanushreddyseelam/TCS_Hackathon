"""Model 1: Machine Failure Prediction (Microsoft PdM Early Warning & UCI AI4I Benchmark)."""

from __future__ import annotations

import json
import logging
from pathlib import Path
from typing import Any

import joblib
import numpy as np
import pandas as pd
from sklearn.ensemble import RandomForestClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import (
    accuracy_score,
    confusion_matrix,
    f1_score,
    precision_score,
    recall_score,
    roc_auc_score,
)
from sklearn.model_selection import train_test_split
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler
from xgboost import XGBClassifier

from src.features.feature_engineering import build_ai4i_features, build_microsoft_failure_features

logger = logging.getLogger(__name__)
PROJECT_ROOT = Path(__file__).resolve().parents[2]
MODELS_DIR = PROJECT_ROOT / "models"
RANDOM_SEED = 42

MS_FEATURES = [
    "volt",
    "rotate",
    "pressure",
    "vibration",
    "volt_mean_6h",
    "volt_std_6h",
    "volt_mean_24h",
    "volt_std_24h",
    "volt_delta_24h",
    "rotate_mean_6h",
    "rotate_std_6h",
    "rotate_mean_24h",
    "rotate_std_24h",
    "rotate_delta_24h",
    "pressure_mean_6h",
    "pressure_std_6h",
    "pressure_mean_24h",
    "pressure_std_24h",
    "pressure_delta_24h",
    "vibration_mean_6h",
    "vibration_std_6h",
    "vibration_mean_24h",
    "vibration_std_24h",
    "vibration_delta_24h",
    "error_count_24h",
    "error_count_48h",
    "hours_since_last_maint",
    "age",
    "model_code",
]

AI4I_FEATURES = [
    "air_temperature_k",
    "process_temperature_k",
    "rotational_speed_rpm",
    "torque_nm",
    "tool_wear_min",
    "product_type_code",
    "temp_diff_k",
    "power_w",
    "overstrain_index",
    "torque_speed_ratio",
    "heat_dissipation_risk",
    "wear_power_interaction",
]


def compute_classification_metrics(y_true: np.ndarray, y_prob: np.ndarray, threshold: float = 0.5) -> dict[str, Any]:
    y_pred = (y_prob >= threshold).astype(int)
    tn, fp, fn, tp = confusion_matrix(y_true, y_pred, labels=[0, 1]).ravel()
    fpr = float(fp / (fp + tn)) if (fp + tn) > 0 else 0.0
    return {
        "accuracy": round(float(accuracy_score(y_true, y_pred)), 4),
        "precision": round(float(precision_score(y_true, y_pred, zero_division=0)), 4),
        "recall": round(float(recall_score(y_true, y_pred, zero_division=0)), 4),
        "f1_score": round(float(f1_score(y_true, y_pred, zero_division=0)), 4),
        "roc_auc": round(float(roc_auc_score(y_true, y_prob)), 4),
        "false_alarm_rate": round(fpr, 4),
        "confusion_matrix": {"tn": int(tn), "fp": int(fp), "fn": int(fn), "tp": int(tp)},
    }


def compute_early_warning_lead_time(
    test_df: pd.DataFrame,
    y_prob: np.ndarray,
    threshold: float = 0.5,
) -> dict[str, Any]:
    """Measure event-level recall and average lead time (hours) before actual failure events."""
    df = test_df[["machineID", "datetime", "failure_next_24h", "hours_to_next_failure"]].copy()
    df["alert"] = (y_prob >= threshold).astype(int)
    pos_df = df[df["failure_next_24h"] == 1].copy()
    if pos_df.empty:
        return {"event_recall": 0.0, "mean_lead_time_hours": 0.0, "detected_events": 0, "total_events": 0}

    # Identify distinct failure events per machine via gaps > 25h in failure window
    pos_df["event_gap"] = pos_df.groupby("machineID")["datetime"].diff().dt.total_seconds().div(3600.0).fillna(999.0)
    pos_df["event_id"] = (pos_df["event_gap"] > 2.0).cumsum()
    event_stats = pos_df.groupby("event_id").agg(
        detected=("alert", "max"),
        max_lead=("hours_to_next_failure", lambda s: float(s[pos_df.loc[s.index, "alert"] == 1].max()) if (pos_df.loc[s.index, "alert"] == 1).any() else np.nan),
    )
    detected_events = int(event_stats["detected"].sum())
    total_events = int(len(event_stats))
    mean_lead = float(event_stats["max_lead"].dropna().mean()) if detected_events > 0 else 0.0
    return {
        "event_recall": round(detected_events / max(1, total_events), 4),
        "mean_lead_time_hours": round(mean_lead, 2),
        "detected_events": detected_events,
        "total_events": total_events,
    }


def extract_feature_importance(model: Any, feature_names: list[str]) -> pd.DataFrame:
    if isinstance(model, Pipeline):
        est = model.named_steps.get("clf")
        if hasattr(est, "coef_"):
            vals = np.abs(est.coef_[0])
        else:
            vals = np.zeros(len(feature_names))
    elif hasattr(model, "feature_importances_"):
        vals = np.asarray(model.feature_importances_, dtype=float)
    else:
        vals = np.zeros(len(feature_names))
    total = vals.sum()
    norm = vals / total if total > 0 else vals
    return pd.DataFrame({"feature": feature_names, "importance": np.round(norm, 6)}).sort_values(
        "importance", ascending=False
    )


def train_microsoft_failure_models() -> dict[str, Any]:
    logger.info("Building Microsoft PdM causal features...")
    df = build_microsoft_failure_features(horizon_hours=24)

    # Strict chronological split with 24h buffer
    train_df = df[df["datetime"] < pd.Timestamp("2015-10-01")].copy()
    test_df = df[df["datetime"] >= pd.Timestamp("2015-10-02")].copy()

    X_train = train_df[MS_FEATURES].to_numpy(dtype=np.float32)
    y_train = train_df["failure_next_24h"].to_numpy(dtype=int)
    X_test = test_df[MS_FEATURES].to_numpy(dtype=np.float32)
    y_test = test_df["failure_next_24h"].to_numpy(dtype=int)

    pos_count = max(1, int(y_train.sum()))
    neg_count = max(1, int((y_train == 0).sum()))
    spw = neg_count / pos_count

    candidates: dict[str, Any] = {
        "LogisticRegression": Pipeline(
            [
                ("scaler", StandardScaler()),
                ("clf", LogisticRegression(max_iter=500, class_weight="balanced", random_state=RANDOM_SEED)),
            ]
        ),
        "RandomForest": RandomForestClassifier(
            n_estimators=120,
            max_depth=12,
            min_samples_leaf=5,
            class_weight="balanced_subsample",
            random_state=RANDOM_SEED,
            n_jobs=-1,
        ),
        "XGBoost": XGBClassifier(
            n_estimators=180,
            max_depth=5,
            learning_rate=0.08,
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
        logger.info("Training Microsoft PdM %s on %d rows...", name, len(X_train))
        model.fit(X_train, y_train)
        y_prob = model.predict_proba(X_test)[:, 1]
        metrics = compute_classification_metrics(y_test, y_prob, threshold=0.5)
        ew = compute_early_warning_lead_time(test_df, y_prob, threshold=0.5)
        metrics.update(ew)
        metrics["task"] = "machine_failure_microsoft_24h"
        metrics["algorithm"] = name
        metrics["split_strategy"] = "chronological_train_lt_2015_10_01_test_ge_2015_10_02"
        metrics["train_rows"] = int(len(X_train))
        metrics["test_rows"] = int(len(X_test))
        metrics["train_positive_rate"] = round(float(y_train.mean()), 4)
        metrics["test_positive_rate"] = round(float(y_test.mean()), 4)
        results.append(metrics)
        trained_models[name] = model

    # Select best model prioritizing F1 + ROC-AUC + Recall for early warning
    best_entry = max(results, key=lambda r: (r["f1_score"] * 0.5 + r["roc_auc"] * 0.3 + r["recall"] * 0.2))
    best_name = best_entry["algorithm"]
    best_model = trained_models[best_name]

    MODELS_DIR.mkdir(parents=True, exist_ok=True)
    joblib.dump(
        {"model": best_model, "features": MS_FEATURES, "algorithm": best_name, "horizon_hours": 24},
        MODELS_DIR / "machine_failure_microsoft.joblib",
    )
    fi = extract_feature_importance(best_model, MS_FEATURES)
    fi["task"] = "machine_failure_microsoft_24h"
    fi["algorithm"] = best_name
    return {"results": results, "best_model": best_name, "feature_importance": fi}


def train_ai4i_failure_models() -> dict[str, Any]:
    logger.info("Building AI4I 2020 features...")
    df = build_ai4i_features()
    X = df[AI4I_FEATURES].to_numpy(dtype=np.float32)
    y = df["machine_failure"].to_numpy(dtype=int)

    X_train, X_test, y_train, y_test = train_test_split(
        X, y, test_size=0.2, stratify=y, random_state=RANDOM_SEED
    )
    spw = max(1, int((y_train == 0).sum())) / max(1, int(y_train.sum()))

    candidates: dict[str, Any] = {
        "LogisticRegression": Pipeline(
            [
                ("scaler", StandardScaler()),
                ("clf", LogisticRegression(max_iter=500, class_weight="balanced", random_state=RANDOM_SEED)),
            ]
        ),
        "RandomForest": RandomForestClassifier(
            n_estimators=200,
            max_depth=14,
            class_weight="balanced_subsample",
            random_state=RANDOM_SEED,
            n_jobs=-1,
        ),
        "XGBoost": XGBClassifier(
            n_estimators=320,
            max_depth=6,
            learning_rate=0.05,
            min_child_weight=2,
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
        logger.info("Training AI4I %s...", name)
        model.fit(X_train, y_train)
        y_prob = model.predict_proba(X_test)[:, 1]
        metrics = compute_classification_metrics(y_test, y_prob, threshold=0.5)
        metrics["task"] = "machine_failure_ai4i_benchmark"
        metrics["algorithm"] = name
        metrics["split_strategy"] = "stratified_80_20_static"
        metrics["train_rows"] = int(len(X_train))
        metrics["test_rows"] = int(len(X_test))
        metrics["train_positive_rate"] = round(float(y_train.mean()), 4)
        metrics["test_positive_rate"] = round(float(y_test.mean()), 4)
        metrics["event_recall"] = metrics["recall"]
        metrics["mean_lead_time_hours"] = 0.0
        results.append(metrics)
        trained_models[name] = model

    best_entry = max(results, key=lambda r: (r["f1_score"] * 0.5 + r["roc_auc"] * 0.3 + r["recall"] * 0.2))
    best_name = best_entry["algorithm"]
    best_model = trained_models[best_name]

    MODELS_DIR.mkdir(parents=True, exist_ok=True)
    joblib.dump(
        {"model": best_model, "features": AI4I_FEATURES, "algorithm": best_name},
        MODELS_DIR / "machine_failure_ai4i.joblib",
    )
    fi = extract_feature_importance(best_model, AI4I_FEATURES)
    fi["task"] = "machine_failure_ai4i_benchmark"
    fi["algorithm"] = best_name
    return {"results": results, "best_model": best_name, "feature_importance": fi}
