"""Model 4: Unsupervised Machine Anomaly Detection (Isolation Forest & Statistical Z-Score)."""

from __future__ import annotations

import logging
from pathlib import Path
from typing import Any

import joblib
import numpy as np
import pandas as pd
from sklearn.ensemble import IsolationForest
from sklearn.metrics import precision_score, recall_score, roc_auc_score
from sklearn.preprocessing import StandardScaler

from src.features.feature_engineering import build_microsoft_failure_features

logger = logging.getLogger(__name__)
PROJECT_ROOT = Path(__file__).resolve().parents[2]
MODELS_DIR = PROJECT_ROOT / "models"
RANDOM_SEED = 42

ANOMALY_FEATURES = [
    "volt",
    "rotate",
    "pressure",
    "vibration",
    "volt_delta_24h",
    "rotate_delta_24h",
    "pressure_delta_24h",
    "vibration_delta_24h",
    "volt_std_6h",
    "rotate_std_6h",
    "pressure_std_6h",
    "vibration_std_6h",
    "error_count_24h",
]


def train_anomaly_models() -> dict[str, Any]:
    logger.info("Training Model 4 (Anomaly Detection: Isolation Forest & Statistical Z-Score)...")
    df = build_microsoft_failure_features(horizon_hours=24)

    train_df = df[df["datetime"] < pd.Timestamp("2015-10-01")].copy()
    test_df = df[df["datetime"] >= pd.Timestamp("2015-10-02")].copy()

    # Fit on normal non-failure telemetry only (unsupervised baseline)
    normal_train = train_df[train_df["failure_next_24h"] == 0]
    if len(normal_train) > 150000:
        normal_train = normal_train.sample(n=150000, random_state=RANDOM_SEED)

    scaler = StandardScaler()
    X_train_scaled = scaler.fit_transform(normal_train[ANOMALY_FEATURES].to_numpy(dtype=np.float32))
    X_test_scaled = scaler.transform(test_df[ANOMALY_FEATURES].to_numpy(dtype=np.float32))
    y_test = test_df["failure_next_24h"].to_numpy(dtype=int)

    iso_forest = IsolationForest(
        n_estimators=120,
        contamination=0.025,
        max_samples=20000,
        random_state=RANDOM_SEED,
        n_jobs=-1,
    )
    iso_forest.fit(X_train_scaled)

    # Higher anomaly_score = more anomalous
    iso_scores = -iso_forest.decision_function(X_test_scaled)
    iso_pred = (iso_forest.predict(X_test_scaled) == -1).astype(int)

    # Statistical Z-score detector (max |z| > 3.0 across any sensor/delta)
    z_max = np.max(np.abs(X_test_scaled), axis=1)
    stat_pred = (z_max > 3.0).astype(int)

    results = [
        {
            "task": "anomaly_detection_telemetry",
            "algorithm": "IsolationForest",
            "split_strategy": "chronological_unsupervised_normal_train",
            "train_rows": int(len(normal_train)),
            "test_rows": int(len(test_df)),
            "accuracy": round(float((iso_pred == y_test).mean()), 4),
            "precision": round(float(precision_score(y_test, iso_pred, zero_division=0)), 4),
            "recall": round(float(recall_score(y_test, iso_pred, zero_division=0)), 4),
            "f1_score": round(
                float(
                    2
                    * precision_score(y_test, iso_pred, zero_division=0)
                    * recall_score(y_test, iso_pred, zero_division=0)
                    / max(
                        1e-9,
                        precision_score(y_test, iso_pred, zero_division=0)
                        + recall_score(y_test, iso_pred, zero_division=0),
                    )
                ),
                4,
            ),
            "roc_auc": round(float(roc_auc_score(y_test, iso_scores)), 4),
            "false_alarm_rate": round(float(iso_pred[y_test == 0].mean()), 4),
            "event_recall": round(float(recall_score(y_test, iso_pred, zero_division=0)), 4),
            "mean_lead_time_hours": 0.0,
            "train_positive_rate": 0.0,
            "test_positive_rate": round(float(y_test.mean()), 4),
            "confusion_matrix": {
                "tn": int(((iso_pred == 0) & (y_test == 0)).sum()),
                "fp": int(((iso_pred == 1) & (y_test == 0)).sum()),
                "fn": int(((iso_pred == 0) & (y_test == 1)).sum()),
                "tp": int(((iso_pred == 1) & (y_test == 1)).sum()),
            },
        },
        {
            "task": "anomaly_detection_telemetry",
            "algorithm": "StatisticalZScore_3Sigma",
            "split_strategy": "chronological_unsupervised_normal_train",
            "train_rows": int(len(normal_train)),
            "test_rows": int(len(test_df)),
            "accuracy": round(float((stat_pred == y_test).mean()), 4),
            "precision": round(float(precision_score(y_test, stat_pred, zero_division=0)), 4),
            "recall": round(float(recall_score(y_test, stat_pred, zero_division=0)), 4),
            "f1_score": round(
                float(
                    2
                    * precision_score(y_test, stat_pred, zero_division=0)
                    * recall_score(y_test, stat_pred, zero_division=0)
                    / max(
                        1e-9,
                        precision_score(y_test, stat_pred, zero_division=0)
                        + recall_score(y_test, stat_pred, zero_division=0),
                    )
                ),
                4,
            ),
            "roc_auc": round(float(roc_auc_score(y_test, z_max)), 4),
            "false_alarm_rate": round(float(stat_pred[y_test == 0].mean()), 4),
            "event_recall": round(float(recall_score(y_test, stat_pred, zero_division=0)), 4),
            "mean_lead_time_hours": 0.0,
            "train_positive_rate": 0.0,
            "test_positive_rate": round(float(y_test.mean()), 4),
            "confusion_matrix": {
                "tn": int(((stat_pred == 0) & (y_test == 0)).sum()),
                "fp": int(((stat_pred == 1) & (y_test == 0)).sum()),
                "fn": int(((stat_pred == 0) & (y_test == 1)).sum()),
                "tp": int(((stat_pred == 1) & (y_test == 1)).sum()),
            },
        },
    ]

    MODELS_DIR.mkdir(parents=True, exist_ok=True)
    joblib.dump(
        {
            "model": iso_forest,
            "scaler": scaler,
            "features": ANOMALY_FEATURES,
            "algorithm": "IsolationForest",
            "z_threshold": 3.0,
        },
        MODELS_DIR / "anomaly_detector.joblib",
    )
    return {"results": results, "best_model": "IsolationForest"}
