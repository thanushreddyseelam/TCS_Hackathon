"""Real-Data Multi-Model Predictive Maintenance & Operations Engine.

Trains and evaluates Pure-NumPy Random Forest models directly on the three
downloaded public datasets:
1. Microsoft Azure PdM (876,100 telemetry hrs + errors + maint -> 5,984 24h windows)
2. UCI AI4I 2020 (10,000 physical machine records + failure modes)
3. HuggingFace MFG005 (3,000 shift-line OEE, workforce & downtime records)

Trained models and held-out test metrics are cached to `data/processed/real_models_bundle.pkl`
for instant (<0.4s) server startup, and can be rebuilt anytime.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
import pickle
from typing import Any
import numpy as np
import pandas as pd

from src.real_data_pipeline import (
    PROCESSED_DIR,
    build_microsoft_pdm_windows,
    load_and_prepare_ai4i,
    load_and_prepare_mfg005,
)


AI4I_FEATURES: list[str] = [
    "type_code",
    "air_temp_c",
    "process_temp_c",
    "temp_diff_k",
    "rpm",
    "torque_nm",
    "power_w",
    "tool_wear_min",
    "wear_torque",
]

PDM_FEATURES: list[str] = [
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
]

MFG_FEATURES: list[str] = [
    "bottleneck_utilisation_pct",
    "takt_time_seconds",
    "designed_cycle_time_seconds",
    "actual_cycle_time_avg_seconds",
    "cycle_time_cov",
    "throughput_rate_ratio",
    "wip_queue_avg_units",
    "wip_queue_max_units",
    "changeover_time_minutes",
    "oee_performance",
    "oee_quality",
    "defect_rate_ppm",
    "first_pass_yield_pct",
    "equipment_age_years",
    "equipment_condition_score",
    "operator_utilisation_pct",
    "operator_skill_num",
    "absenteeism_rate_pct",
    "crew_gap",
    "overtime_hours",
    "energy_consumption_kwh",
    "peak_demand_kw",
    "coolant_consumption_litres",
]

PDM_COMP_LABELS: dict[int, str] = {
    0: "Nominal Operation",
    1: "Power/Drive Unit (comp1)",
    2: "Spindle/Bearing Assembly (comp2)",
    3: "Pressure/Hydraulic Valve (comp3)",
    4: "Feeder/Actuator Module (comp4)",
}

AI4I_MODE_LABELS: dict[int, str] = {
    0: "Nominal Operation",
    1: "Tool Wear Failure (TWF)",
    2: "Heat Dissipation Failure (HDF)",
    3: "Power / Voltage Fault (PWF)",
    4: "Overstrain / Mechanical Jam (OSF)",
    5: "Random Operational Fault (RNF)",
}


@dataclass
class _TreeNode:
    feature_idx: int | None = None
    threshold: float | None = None
    left: _TreeNode | None = None
    right: _TreeNode | None = None
    value: np.ndarray | float | None = None


class _FastDecisionTree:
    """CART decision tree using quantile candidate splits."""

    def __init__(
        self,
        task: str = "classification",
        n_classes: int = 2,
        max_depth: int = 9,
        min_samples_leaf: int = 4,
        max_features: int = 6,
        n_bins: int = 24,
        rng: np.random.Generator | None = None,
    ) -> None:
        self.task = task
        self.n_classes = n_classes
        self.max_depth = max_depth
        self.min_samples_leaf = min_samples_leaf
        self.max_features = max_features
        self.n_bins = n_bins
        self.rng = rng or np.random.default_rng(0)
        self.root: _TreeNode | None = None
        self.feature_importances_: np.ndarray | None = None

    def fit(self, X: np.ndarray, y: np.ndarray) -> None:
        n_features = X.shape[1]
        self.feature_importances_ = np.zeros(n_features, dtype=float)
        quantiles = np.linspace(0.03, 0.97, self.n_bins)
        self._thresholds = [np.unique(np.quantile(X[:, j], quantiles)) for j in range(n_features)]
        self.root = self._build(X, y, depth=0)
        total = self.feature_importances_.sum()
        if total > 0:
            self.feature_importances_ /= total

    def _leaf_value(self, y: np.ndarray) -> np.ndarray | float:
        if self.task == "classification":
            counts = np.bincount(y.astype(int), minlength=self.n_classes).astype(float)
            return counts / max(1.0, counts.sum())
        return float(np.mean(y))

    def _impurity(self, y: np.ndarray) -> float:
        if len(y) == 0:
            return 0.0
        if self.task == "classification":
            probs = np.bincount(y.astype(int), minlength=self.n_classes) / len(y)
            return float(1.0 - np.sum(probs * probs))
        return float(np.var(y))

    def _build(self, X: np.ndarray, y: np.ndarray, depth: int) -> _TreeNode:
        n_samples, n_features = X.shape
        if (
            depth >= self.max_depth
            or n_samples < 2 * self.min_samples_leaf
            or (self.task == "classification" and np.all(y == y[0]))
            or (self.task == "regression" and np.var(y) < 1e-6)
        ):
            return _TreeNode(value=self._leaf_value(y))

        parent_imp = self._impurity(y)
        best_gain = 0.0
        best_feat: int | None = None
        best_thr: float | None = None
        best_mask: np.ndarray | None = None

        feat_indices = self.rng.choice(n_features, size=min(self.max_features, n_features), replace=False)

        for f_idx in feat_indices:
            col = X[:, f_idx]
            for thr in self._thresholds[f_idx]:
                left_mask = col <= thr
                n_left = int(left_mask.sum())
                n_right = n_samples - n_left
                if n_left < self.min_samples_leaf or n_right < self.min_samples_leaf:
                    continue

                weighted_imp = (
                    n_left * self._impurity(y[left_mask]) + n_right * self._impurity(y[~left_mask])
                ) / n_samples
                gain = parent_imp - weighted_imp
                if gain > best_gain:
                    best_gain = gain
                    best_feat = int(f_idx)
                    best_thr = float(thr)
                    best_mask = left_mask

        if best_feat is None or best_mask is None or best_thr is None:
            return _TreeNode(value=self._leaf_value(y))

        assert self.feature_importances_ is not None
        self.feature_importances_[best_feat] += best_gain * n_samples
        left_node = self._build(X[best_mask], y[best_mask], depth + 1)
        right_node = self._build(X[~best_mask], y[~best_mask], depth + 1)
        return _TreeNode(feature_idx=best_feat, threshold=best_thr, left=left_node, right=right_node)

    def _predict_one(self, row: np.ndarray, node: _TreeNode) -> np.ndarray | float:
        while node.feature_idx is not None and node.threshold is not None:
            if row[node.feature_idx] <= node.threshold:
                assert node.left is not None
                node = node.left
            else:
                assert node.right is not None
                node = node.right
        assert node.value is not None
        return node.value

    def predict(self, X: np.ndarray) -> np.ndarray:
        assert self.root is not None
        return np.array([self._predict_one(X[i], self.root) for i in range(len(X))])


class _NumpyRandomForest:
    """Bootstrap-aggregated ensemble of _FastDecisionTree."""

    def __init__(
        self,
        task: str = "classification",
        n_classes: int = 2,
        n_trees: int = 50,
        max_depth: int = 9,
        min_samples_leaf: int = 4,
        max_features: int = 6,
        n_bins: int = 24,
        seed: int = 42,
    ) -> None:
        self.task = task
        self.n_classes = n_classes
        self.n_trees = n_trees
        self.max_depth = max_depth
        self.min_samples_leaf = min_samples_leaf
        self.max_features = max_features
        self.n_bins = n_bins
        self.seed = seed
        self.trees: list[_FastDecisionTree] = []
        self.feature_importances_: np.ndarray | None = None

    def fit(self, X: np.ndarray, y: np.ndarray) -> None:
        rng = np.random.default_rng(self.seed)
        n = len(X)
        self.trees = []
        imp_acc = np.zeros(X.shape[1], dtype=float)

        for t in range(self.n_trees):
            idx = rng.integers(0, n, size=n)
            tree = _FastDecisionTree(
                task=self.task,
                n_classes=self.n_classes,
                max_depth=self.max_depth,
                min_samples_leaf=self.min_samples_leaf,
                max_features=self.max_features,
                n_bins=self.n_bins,
                rng=np.random.default_rng(self.seed + t + 1),
            )
            tree.fit(X[idx], y[idx])
            self.trees.append(tree)
            if tree.feature_importances_ is not None:
                imp_acc += tree.feature_importances_

        if imp_acc.sum() > 0:
            imp_acc /= imp_acc.sum()
        self.feature_importances_ = imp_acc

    def predict(self, X: np.ndarray) -> np.ndarray:
        return np.mean([tree.predict(X) for tree in self.trees], axis=0)


def _compute_roc_auc(y_true: np.ndarray, y_score: np.ndarray) -> float:
    pos = y_true == 1
    n_pos = int(pos.sum())
    n_neg = int((~pos).sum())
    if n_pos == 0 or n_neg == 0:
        return 1.0
    order = np.argsort(-y_score, kind="mergesort")
    y_sorted = y_true[order]
    tps = np.cumsum(y_sorted == 1)
    fps = np.cumsum(y_sorted == 0)
    tpr = np.concatenate(([0.0], tps / n_pos))
    fpr = np.concatenate(([0.0], fps / n_neg))
    return float(np.trapezoid(tpr, fpr))


def _binary_metrics(y_true: np.ndarray, probs: np.ndarray, threshold: float = 0.5) -> dict[str, Any]:
    pred = (probs >= threshold).astype(int)
    tp = int(np.sum((pred == 1) & (y_true == 1)))
    fp = int(np.sum((pred == 1) & (y_true == 0)))
    tn = int(np.sum((pred == 0) & (y_true == 0)))
    fn = int(np.sum((pred == 0) & (y_true == 1)))
    acc = (tp + tn) / len(y_true)
    prec = tp / max(1, tp + fp)
    rec = tp / max(1, tp + fn)
    f1 = (2 * prec * rec) / max(1e-9, prec + rec)
    auc = _compute_roc_auc(y_true, probs)
    return {
        "test_samples": int(len(y_true)),
        "accuracy_pct": round(acc * 100.0, 2),
        "precision_pct": round(prec * 100.0, 2),
        "recall_pct": round(rec * 100.0, 2),
        "f1_score_pct": round(f1 * 100.0, 2),
        "roc_auc": round(auc, 4),
        "confusion_matrix": {"tp": tp, "fp": fp, "tn": tn, "fn": fn},
    }


def _stratified_split(y: np.ndarray, train_frac: float = 0.8, seed: int = 42) -> tuple[np.ndarray, np.ndarray]:
    rng = np.random.default_rng(seed)
    tr_parts, te_parts = [], []
    for cls in np.unique(y):
        c_idx = np.where(y == cls)[0]
        rng.shuffle(c_idx)
        sp = int(len(c_idx) * train_frac)
        tr_parts.append(c_idx[:sp])
        te_parts.append(c_idx[sp:])
    return np.concatenate(tr_parts), np.concatenate(te_parts)


class MultiDatasetRiskEngine:
    """Unified Random Forest engine trained on Microsoft PdM, UCI AI4I 2020, and HuggingFace MFG005."""

    BUNDLE_PATH = PROCESSED_DIR / "real_models_bundle.pkl"

    def __init__(self) -> None:
        self.pdm_clf: _NumpyRandomForest | None = None
        self.pdm_comp_clf: _NumpyRandomForest | None = None
        self.pdm_ttd_reg: _NumpyRandomForest | None = None
        self.ai4i_clf: _NumpyRandomForest | None = None
        self.ai4i_mode_clf: _NumpyRandomForest | None = None
        self.mfg_clf: _NumpyRandomForest | None = None
        self.metrics: dict[str, Any] = {}
        self.dataset_stats: dict[str, Any] = {}
        self.is_trained = False

    def load_or_train(self, force_retrain: bool = False) -> dict[str, Any]:
        """Load cached real-data models if present, otherwise train & evaluate all 3 datasets."""
        if self.BUNDLE_PATH.exists() and not force_retrain:
            with open(self.BUNDLE_PATH, "rb") as f:
                bundle = pickle.load(f)
            self.pdm_clf = bundle["pdm_clf"]
            self.pdm_comp_clf = bundle["pdm_comp_clf"]
            self.pdm_ttd_reg = bundle["pdm_ttd_reg"]
            self.ai4i_clf = bundle["ai4i_clf"]
            self.ai4i_mode_clf = bundle["ai4i_mode_clf"]
            self.mfg_clf = bundle["mfg_clf"]
            self.metrics = bundle["metrics"]
            self.dataset_stats = bundle["dataset_stats"]
            self.is_trained = True
            return self.metrics

        return self.train_and_evaluate()

    def train_and_evaluate(self) -> dict[str, Any]:
        """Train and benchmark all models on the 3 real public datasets."""
        # 1. Microsoft Azure PdM (876k telemetry -> 5,984 24h windows)
        pdm_df, pdm_stats = build_microsoft_pdm_windows()
        X_pdm = pdm_df[PDM_FEATURES].to_numpy(dtype=float)
        y_pdm = pdm_df["failure_next_24h"].to_numpy(dtype=int)
        y_pdm_comp = pdm_df["failure_comp"].to_numpy(dtype=int)
        y_pdm_ttd = pdm_df["hours_to_fail"].to_numpy(dtype=float)

        tr_p, te_p = _stratified_split(y_pdm_comp, 0.8, seed=42)
        self.pdm_clf = _NumpyRandomForest("classification", 2, n_trees=50, max_depth=9, min_samples_leaf=4, max_features=7, seed=11)
        self.pdm_clf.fit(X_pdm[tr_p], y_pdm[tr_p])
        pdm_probs = self.pdm_clf.predict(X_pdm[te_p])[:, 1]
        pdm_metrics = _binary_metrics(y_pdm[te_p], pdm_probs, threshold=0.5)

        self.pdm_comp_clf = _NumpyRandomForest("classification", 5, n_trees=40, max_depth=9, min_samples_leaf=4, max_features=7, seed=13)
        self.pdm_comp_clf.fit(X_pdm[tr_p], y_pdm_comp[tr_p])
        comp_pred = np.argmax(self.pdm_comp_clf.predict(X_pdm[te_p]), axis=1)
        pdm_metrics["cause_accuracy_pct"] = round(float(np.mean(comp_pred == y_pdm_comp[te_p]) * 100.0), 2)

        self.pdm_ttd_reg = _NumpyRandomForest("regression", n_trees=40, max_depth=9, min_samples_leaf=4, max_features=7, seed=15)
        self.pdm_ttd_reg.fit(X_pdm[tr_p], y_pdm_ttd[tr_p])
        ttd_pred = self.pdm_ttd_reg.predict(X_pdm[te_p])
        pdm_metrics["ttd_mae_hours"] = round(float(np.mean(np.abs(ttd_pred - y_pdm_ttd[te_p]))), 2)

        # Single-sensor baseline on Microsoft PdM (vibration_mean_24h > 44.5 only)
        vib_col = X_pdm[te_p, PDM_FEATURES.index("vibration_mean_24h")]
        base_pdm = (vib_col > 44.5).astype(int)
        base_pdm_acc = float(np.mean(base_pdm == y_pdm[te_p]) * 100.0)
        pdm_metrics["single_sensor_baseline_acc_pct"] = round(base_pdm_acc, 2)
        pdm_metrics["accuracy_gain_pct"] = round(pdm_metrics["accuracy_pct"] - base_pdm_acc, 2)

        # 2. UCI AI4I 2020 (10,000 rows)
        ai4i_df, ai4i_stats = load_and_prepare_ai4i()
        X_ai = ai4i_df[AI4I_FEATURES].to_numpy(dtype=float)
        y_ai = ai4i_df["failure"].to_numpy(dtype=int)
        y_ai_mode = ai4i_df["failure_mode"].to_numpy(dtype=int)
        tr_a, te_a = _stratified_split(y_ai, 0.8, seed=42)
        pos_tr = tr_a[y_ai[tr_a] == 1]
        tr_a_bal = np.concatenate([tr_a, np.repeat(pos_tr, 6)])

        self.ai4i_clf = _NumpyRandomForest("classification", 2, n_trees=50, max_depth=10, min_samples_leaf=2, max_features=6, seed=7)
        self.ai4i_clf.fit(X_ai[tr_a_bal], y_ai[tr_a_bal])
        ai_probs = self.ai4i_clf.predict(X_ai[te_a])[:, 1]
        ai_metrics = _binary_metrics(y_ai[te_a], ai_probs, threshold=0.55)

        self.ai4i_mode_clf = _NumpyRandomForest("classification", 6, n_trees=35, max_depth=10, min_samples_leaf=2, max_features=6, seed=23)
        self.ai4i_mode_clf.fit(X_ai[tr_a_bal], y_ai_mode[tr_a_bal])
        mode_pred = np.argmax(self.ai4i_mode_clf.predict(X_ai[te_a]), axis=1)
        ai_metrics["mode_accuracy_pct"] = round(float(np.mean(mode_pred == y_ai_mode[te_a]) * 100.0), 2)

        # 3. HuggingFace MFG005 (3,000 shift-line records)
        mfg_df, _, mfg_stats = load_and_prepare_mfg005()
        X_mfg = mfg_df[MFG_FEATURES].to_numpy(dtype=float)
        y_mfg = (mfg_df["oee_overall"] < 0.62).astype(int).to_numpy()
        tr_m, te_m = _stratified_split(y_mfg, 0.8, seed=42)

        self.mfg_clf = _NumpyRandomForest("classification", 2, n_trees=50, max_depth=9, min_samples_leaf=3, max_features=8, seed=17)
        self.mfg_clf.fit(X_mfg[tr_m], y_mfg[tr_m])
        mfg_probs = self.mfg_clf.predict(X_mfg[te_m])[:, 1]
        mfg_metrics = _binary_metrics(y_mfg[te_m], mfg_probs, threshold=0.5)

        assert self.pdm_clf.feature_importances_ is not None
        pdm_fi = [
            {"feature": f, "importance_pct": round(float(imp * 100.0), 1)}
            for f, imp in sorted(zip(PDM_FEATURES, self.pdm_clf.feature_importances_), key=lambda x: x[1], reverse=True)
        ]
        assert self.ai4i_clf.feature_importances_ is not None
        ai_fi = [
            {"feature": f, "importance_pct": round(float(imp * 100.0), 1)}
            for f, imp in sorted(zip(AI4I_FEATURES, self.ai4i_clf.feature_importances_), key=lambda x: x[1], reverse=True)
        ]

        # Total records processed across the 3 datasets
        total_training_records = int(len(pdm_df) + len(ai4i_df) + len(mfg_df))
        total_raw_records = int(pdm_stats["raw_telemetry_rows"] + ai4i_stats["raw_rows"] + mfg_stats["shift_records"])

        self.dataset_stats = {
            "pdm": pdm_stats,
            "ai4i": ai4i_stats,
            "mfg005": mfg_stats,
            "total_raw_records": total_raw_records,
            "total_model_records": total_training_records,
        }

        self.metrics = {
            "primary_accuracy_pct": pdm_metrics["accuracy_pct"],
            "primary_roc_auc": pdm_metrics["roc_auc"],
            "single_sensor_baseline_pct": pdm_metrics["single_sensor_baseline_acc_pct"],
            "accuracy_gain_pct": pdm_metrics["accuracy_gain_pct"],
            "pdm_model": {**pdm_metrics, "top_features": pdm_fi[:6]},
            "ai4i_model": {**ai_metrics, "top_features": ai_fi[:6]},
            "mfg005_model": mfg_metrics,
        }
        self.is_trained = True

        PROCESSED_DIR.mkdir(parents=True, exist_ok=True)
        with open(self.BUNDLE_PATH, "wb") as f:
            pickle.dump(
                {
                    "pdm_clf": self.pdm_clf,
                    "pdm_comp_clf": self.pdm_comp_clf,
                    "pdm_ttd_reg": self.pdm_ttd_reg,
                    "ai4i_clf": self.ai4i_clf,
                    "ai4i_mode_clf": self.ai4i_mode_clf,
                    "mfg_clf": self.mfg_clf,
                    "metrics": self.metrics,
                    "dataset_stats": self.dataset_stats,
                },
                f,
            )
        return self.metrics

    def predict_lines(self, features_df: pd.DataFrame) -> list[dict[str, Any]]:
        """Run all 3 real-dataset-trained models + operator note severity fusion per production line."""
        if not self.is_trained:
            raise RuntimeError("MultiDatasetRiskEngine must be loaded or trained before inference.")

        assert self.pdm_clf and self.pdm_comp_clf and self.pdm_ttd_reg
        assert self.ai4i_clf and self.ai4i_mode_clf and self.mfg_clf

        X_pdm = features_df[PDM_FEATURES].to_numpy(dtype=float)
        X_ai = features_df[AI4I_FEATURES].to_numpy(dtype=float)
        X_mfg = features_df[MFG_FEATURES].to_numpy(dtype=float)

        pdm_probs = self.pdm_clf.predict(X_pdm)[:, 1]
        pdm_comp_probs = self.pdm_comp_clf.predict(X_pdm)
        pdm_ttd = self.pdm_ttd_reg.predict(X_pdm)

        ai_probs = self.ai4i_clf.predict(X_ai)[:, 1]
        ai_mode_probs = self.ai4i_mode_clf.predict(X_ai)

        mfg_probs = self.mfg_clf.predict(X_mfg)[:, 1]

        results: list[dict[str, Any]] = []
        for idx in range(len(features_df)):
            row = features_df.iloc[idx]
            p_pdm = float(pdm_probs[idx])
            p_ai = float(ai_probs[idx])
            p_mfg = float(mfg_probs[idx])

            # Unstructured operator note risk boost (multi-signal floor confirmation)
            nlp_max = float(
                max(
                    row["text_mech_score"],
                    row["text_mat_score"],
                    row["text_elec_score"],
                    row["text_qual_score"],
                )
            )
            # Supply/material bottleneck risk from inventory + supplier delay
            mat_pressure = float(
                np.clip((2.5 - float(row["raw_buffer_hours"])) / 2.2, 0.0, 1.0)
                * np.clip(float(row["supplier_delay_hours"]) / 3.0, 0.25, 1.0)
            )

            # Combined risk probability across all 3 models + floor/material context
            blended_prob = float(
                np.clip(
                    0.38 * p_pdm + 0.27 * p_ai + 0.20 * p_mfg + 0.15 * max(nlp_max, mat_pressure),
                    0.02,
                    0.98,
                )
            )

            # Determine plain-English probable cause across signals
            if row["text_mat_score"] >= 0.45 or mat_pressure >= 0.45:
                cause = "Material Shortage & Supply Delay"
            elif p_ai >= max(p_pdm, p_mfg) and p_ai >= 0.35:
                ai_cls = int(np.argmax(ai_mode_probs[idx][1:]) + 1)
                cause = AI4I_MODE_LABELS[ai_cls]
            elif p_pdm >= 0.45 or row["error_total_24h"] >= 2:
                comp_cls = int(np.argmax(pdm_comp_probs[idx][1:]) + 1)
                cause = PDM_COMP_LABELS[comp_cls]
            elif p_mfg >= 0.50 or row["scrap_rate_pct"] >= 3.0:
                cause = "OEE Bottleneck & Quality Drift"
            else:
                cause = "Healthy Operation"

            # Estimate hours until disruption (blended with raw material buffer if material-driven)
            est_ttd = float(np.clip(pdm_ttd[idx] / 3.5, 1.2, 16.0))
            if "Material" in cause:
                est_ttd = float(np.clip(min(est_ttd, float(row["raw_buffer_hours"]) + 1.2), 0.8, 12.0))
            elif blended_prob >= 0.70:
                est_ttd = float(np.clip(est_ttd, 1.5, 4.8))
            elif blended_prob < 0.30:
                est_ttd = float(np.clip(est_ttd, 9.0, 24.0))

            results.append(
                {
                    "line_id": str(row["line_id"]),
                    "disruption_probability": round(blended_prob, 4),
                    "disruption_probability_pct": round(blended_prob * 100.0, 1),
                    "predicted_cause": cause,
                    "estimated_ttd_hours": round(est_ttd, 1),
                    "model_breakdown": {
                        "microsoft_pdm_pct": round(p_pdm * 100.0, 1),
                        "uci_ai4i_pct": round(p_ai * 100.0, 1),
                        "mfg005_oee_pct": round(p_mfg * 100.0, 1),
                        "operator_nlp_pct": round(nlp_max * 100.0, 1),
                    },
                }
            )
        return results
