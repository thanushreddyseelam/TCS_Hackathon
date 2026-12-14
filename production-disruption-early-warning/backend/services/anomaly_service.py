"""Anomaly detection service using trained Isolation Forest and statistical Z-score bounds."""

from __future__ import annotations

from typing import Any

import numpy as np

from backend.services.data_loader import get_datastore


def score_telemetry_anomaly(feature_dict: dict[str, float]) -> dict[str, Any]:
    ds = get_datastore()
    artifact = ds.models.get("anomaly_detector")
    if not artifact:
        return {"is_anomaly": False, "anomaly_score_norm": 0.0, "max_z_score": 0.0}

    features = artifact["features"]
    scaler = artifact["scaler"]
    iso_forest = artifact["model"]
    z_thresh = float(artifact.get("z_threshold", 3.0))

    vec = np.array([[float(feature_dict.get(f, 0.0)) for f in features]], dtype=np.float32)
    vec_scaled = scaler.transform(vec)
    raw_score = float(-iso_forest.decision_function(vec_scaled)[0])
    # Map decision function offset smoothly to [0, 1]
    score_norm = float(np.clip((raw_score + 0.15) / 0.35, 0.0, 1.0))
    max_z = float(np.max(np.abs(vec_scaled)))
    is_anom = bool(iso_forest.predict(vec_scaled)[0] == -1 or max_z > z_thresh)
    return {
        "is_anomaly": is_anom,
        "anomaly_score_norm": round(score_norm, 4),
        "max_z_score": round(max_z, 3),
    }
