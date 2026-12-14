"""Pure-NumPy Multi-Signal Random Forest Engine & Benchmark Evaluator.

Trains three models on the 17-feature multi-signal manufacturing dataset
(telemetry + inventory + shift workforce + quality + operator NLP signals):
1. Binary Disruption Classifier -> Disruption Probability (0-100%)
2. Multi-Class Cause Classifier -> Probable Failure Category
3. Time-to-Disruption Regressor -> Estimated Hours Until Stoppage

Uses vectorized NumPy histogram-quantile split search so training completes in
~0.6 seconds with zero external Cython/DLL dependencies.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any
import numpy as np
import pandas as pd


FEATURE_COLUMNS: list[str] = [
    "temp_c",
    "vibration_mms",
    "motor_current_a",
    "cycle_time_drift_pct",
    "coolant_pressure_bar",
    "spare_part_stock",
    "raw_buffer_hours",
    "supplier_delay_hours",
    "crew_deficit_ratio",
    "operator_fatigue_idx",
    "handover_gap_mins",
    "scrap_rate_pct",
    "dimensional_variance_mm",
    "text_mech_score",
    "text_mat_score",
    "text_elec_score",
    "text_qual_score",
]

CAUSE_LABELS: dict[int, str] = {
    0: "Nominal Operation",
    1: "Mechanical Failure",
    2: "Material Shortage",
    3: "Electrical/Sensor Fault",
    4: "Quality/Calibration Hold",
}


@dataclass
class _TreeNode:
    feature_idx: int | None = None
    threshold: float | None = None
    left: _TreeNode | None = None
    right: _TreeNode | None = None
    value: np.ndarray | float | None = None  # class probs or scalar regression mean


class _FastDecisionTree:
    """CART decision tree (Gini for classification, MSE for regression) using quantile thresholds."""

    def __init__(
        self,
        task: str = "classification",
        n_classes: int = 2,
        max_depth: int = 8,
        min_samples_leaf: int = 4,
        max_features: int = 7,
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
        # Precompute candidate thresholds per feature
        quantiles = np.linspace(0.05, 0.95, self.n_bins)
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
            thrs = self._thresholds[f_idx]
            for thr in thrs:
                left_mask = col <= thr
                n_left = int(left_mask.sum())
                n_right = n_samples - n_left
                if n_left < self.min_samples_leaf or n_right < self.min_samples_leaf:
                    continue

                y_left = y[left_mask]
                y_right = y[~left_mask]
                weighted_imp = (n_left * self._impurity(y_left) + n_right * self._impurity(y_right)) / n_samples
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
        preds = [self._predict_one(X[i], self.root) for i in range(len(X))]
        return np.array(preds)


class _NumpyRandomForest:
    """Bootstrap-aggregated ensemble of _FastDecisionTree."""

    def __init__(
        self,
        task: str = "classification",
        n_classes: int = 2,
        n_trees: int = 40,
        max_depth: int = 6,
        min_samples_leaf: int = 8,
        max_features: int = 5,
        seed: int = 42,
    ) -> None:
        self.task = task
        self.n_classes = n_classes
        self.n_trees = n_trees
        self.max_depth = max_depth
        self.min_samples_leaf = min_samples_leaf
        self.max_features = max_features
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
        preds = np.mean([tree.predict(X) for tree in self.trees], axis=0)
        return preds


def _compute_roc_auc(y_true: np.ndarray, y_score: np.ndarray) -> float:
    """Exact trapezoidal ROC-AUC using rank ordering."""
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


class MultiSignalRiskEngine:
    """Trained predictive risk, failure-cause, and time-to-disruption engine."""

    def __init__(self) -> None:
        self.risk_clf = _NumpyRandomForest(
            task="classification", n_classes=2, n_trees=60, max_depth=8, min_samples_leaf=4, max_features=7, seed=7
        )
        self.cause_clf = _NumpyRandomForest(
            task="classification", n_classes=5, n_trees=45, max_depth=8, min_samples_leaf=4, max_features=7, seed=19
        )
        self.ttd_reg = _NumpyRandomForest(
            task="regression", n_trees=45, max_depth=8, min_samples_leaf=4, max_features=7, seed=31
        )
        self.metrics: dict[str, Any] = {}
        self.is_trained = False

    def train_and_evaluate(self, df: pd.DataFrame) -> dict[str, Any]:
        """Stratified 80/20 split training + benchmark comparison against single-sensor baseline."""
        X = df[FEATURE_COLUMNS].to_numpy(dtype=float)
        y_bin = df["disrupted"].to_numpy(dtype=int)
        y_cause = df["cause_category"].to_numpy(dtype=int)
        y_ttd = df["time_to_disruption_h"].to_numpy(dtype=float)

        # Stratified 80/20 split
        rng = np.random.default_rng(42)
        train_idx_parts = []
        test_idx_parts = []
        for cls in np.unique(y_cause):
            cls_idx = np.where(y_cause == cls)[0]
            rng.shuffle(cls_idx)
            split = int(len(cls_idx) * 0.8)
            train_idx_parts.append(cls_idx[:split])
            test_idx_parts.append(cls_idx[split:])

        train_idx = np.concatenate(train_idx_parts)
        test_idx = np.concatenate(test_idx_parts)

        X_train, X_test = X[train_idx], X[test_idx]
        yb_train, yb_test = y_bin[train_idx], y_bin[test_idx]
        yc_train, yc_test = y_cause[train_idx], y_cause[test_idx]
        yt_train, yt_test = y_ttd[train_idx], y_ttd[test_idx]

        self.risk_clf.fit(X_train, yb_train)
        self.cause_clf.fit(X_train, yc_train)
        self.ttd_reg.fit(X_train, yt_train)
        self.is_trained = True

        # Evaluate multi-signal model on held-out test set
        prob_test = self.risk_clf.predict(X_test)[:, 1]
        pred_bin = (prob_test >= 0.5).astype(int)

        tp = int(np.sum((pred_bin == 1) & (yb_test == 1)))
        fp = int(np.sum((pred_bin == 1) & (yb_test == 0)))
        tn = int(np.sum((pred_bin == 0) & (yb_test == 0)))
        fn = int(np.sum((pred_bin == 0) & (yb_test == 1)))

        accuracy = (tp + tn) / len(yb_test)
        precision = tp / max(1, tp + fp)
        recall = tp / max(1, tp + fn)
        f1 = (2 * precision * recall) / max(1e-9, precision + recall)
        roc_auc = _compute_roc_auc(yb_test, prob_test)

        # Cause classifier accuracy
        cause_probs = self.cause_clf.predict(X_test)
        cause_pred = np.argmax(cause_probs, axis=1)
        cause_acc = float(np.mean(cause_pred == yc_test))

        # Time-to-disruption MAE
        ttd_pred = self.ttd_reg.predict(X_test)
        ttd_mae = float(np.mean(np.abs(ttd_pred - yt_test)))

        # Naive Single-Sensor Baseline (only temp > 73°C or vibration > 4.0 mm/s)
        temp_col = X_test[:, FEATURE_COLUMNS.index("temp_c")]
        vib_col = X_test[:, FEATURE_COLUMNS.index("vibration_mms")]
        baseline_pred = ((temp_col > 73.0) | (vib_col > 4.0)).astype(int)
        baseline_acc = float(np.mean(baseline_pred == yb_test))
        b_tp = int(np.sum((baseline_pred == 1) & (yb_test == 1)))
        b_fp = int(np.sum((baseline_pred == 1) & (yb_test == 0)))
        b_fn = int(np.sum((baseline_pred == 0) & (yb_test == 1)))
        b_prec = b_tp / max(1, b_tp + b_fp)
        b_rec = b_tp / max(1, b_tp + b_fn)
        baseline_f1 = (2 * b_prec * b_rec) / max(1e-9, b_prec + b_rec)

        assert self.risk_clf.feature_importances_ is not None
        fi_pairs = [
            {"feature": feat, "importance_pct": round(float(imp * 100.0), 1)}
            for feat, imp in sorted(
                zip(FEATURE_COLUMNS, self.risk_clf.feature_importances_),
                key=lambda x: x[1],
                reverse=True,
            )
        ]

        self.metrics = {
            "train_samples": int(len(X_train)),
            "test_samples": int(len(X_test)),
            "accuracy_pct": round(accuracy * 100.0, 2),
            "precision_pct": round(precision * 100.0, 2),
            "recall_pct": round(recall * 100.0, 2),
            "f1_score_pct": round(f1 * 100.0, 2),
            "roc_auc": round(roc_auc, 4),
            "cause_accuracy_pct": round(cause_acc * 100.0, 2),
            "ttd_mae_hours": round(ttd_mae, 2),
            "confusion_matrix": {"tp": tp, "fp": fp, "tn": tn, "fn": fn},
            "single_sensor_baseline": {
                "accuracy_pct": round(baseline_acc * 100.0, 2),
                "f1_score_pct": round(baseline_f1 * 100.0, 2),
                "accuracy_gain_pct": round((accuracy - baseline_acc) * 100.0, 2),
            },
            "top_feature_importances": fi_pairs[:8],
        }
        return self.metrics

    def predict_lines(self, features_df: pd.DataFrame) -> list[dict[str, Any]]:
        """Run risk, probable cause, and time-to-disruption inference for each production line."""
        if not self.is_trained:
            raise RuntimeError("MultiSignalRiskEngine must be trained before inference.")

        X = features_df[FEATURE_COLUMNS].to_numpy(dtype=float)
        risk_probs = self.risk_clf.predict(X)[:, 1]
        cause_probs = self.cause_clf.predict(X)
        ttd_hours = self.ttd_reg.predict(X)

        results: list[dict[str, Any]] = []
        for idx in range(len(features_df)):
            prob = float(np.clip(risk_probs[idx], 0.01, 0.99))
            # Pick highest non-nominal cause when risk >= 0.35, else Nominal
            c_probs = cause_probs[idx]
            if prob >= 0.35:
                cause_idx = int(np.argmax(c_probs[1:]) + 1)
            else:
                cause_idx = int(np.argmax(c_probs))

            results.append(
                {
                    "line_id": str(features_df.iloc[idx]["line_id"]),
                    "disruption_probability": round(prob, 4),
                    "disruption_probability_pct": round(prob * 100.0, 1),
                    "predicted_cause": CAUSE_LABELS[cause_idx],
                    "estimated_ttd_hours": round(float(np.clip(ttd_hours[idx], 0.5, 12.0)), 1),
                }
            )
        return results
