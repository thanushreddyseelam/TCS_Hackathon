"""Orchestrate Phase 4 EDA summary and Phase 5 ML Training & Model Evaluation."""

from __future__ import annotations

import json
import logging
from pathlib import Path
from typing import Any

import pandas as pd

from src.models.anomaly_detection import train_anomaly_models
from src.models.disruption_prediction import train_disruption_models
from src.models.machine_failure import train_ai4i_failure_models, train_microsoft_failure_models
from src.models.quality_prediction import train_quality_models

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
)
logger = logging.getLogger(__name__)

PROJECT_ROOT = Path(__file__).resolve().parents[2]
MODELS_DIR = PROJECT_ROOT / "models"


def run_all_training() -> dict[str, Any]:
    MODELS_DIR.mkdir(parents=True, exist_ok=True)

    ms_res = train_microsoft_failure_models()
    ai4i_res = train_ai4i_failure_models()
    dis_res = train_disruption_models()
    qual_res = train_quality_models()
    anom_res = train_anomaly_models()

    all_rows = (
        ms_res["results"]
        + ai4i_res["results"]
        + dis_res["results"]
        + qual_res["results"]
        + anom_res["results"]
    )
    comp_df = pd.DataFrame(all_rows)
    comp_df.to_csv(MODELS_DIR / "model_comparison.csv", index=False)

    fi_df = pd.concat(
        [
            ms_res["feature_importance"],
            ai4i_res["feature_importance"],
            dis_res["feature_importance"],
            qual_res["feature_importance"],
        ],
        ignore_index=True,
    )
    fi_df.to_csv(MODELS_DIR / "feature_importance.csv", index=False)

    best_summary = {
        "machine_failure_microsoft_24h": ms_res["best_model"],
        "machine_failure_ai4i_benchmark": ai4i_res["best_model"],
        "production_disruption_risk": dis_res["best_model"],
        "quality_deviation_prediction": qual_res["best_model"],
        "anomaly_detection_telemetry": anom_res["best_model"],
    }
    (MODELS_DIR / "best_models.json").write_text(json.dumps(best_summary, indent=2), encoding="utf-8")

    write_evaluation_report(comp_df, fi_df, best_summary)
    logger.info("All ML models trained and evaluated. Reports saved in %s", MODELS_DIR)
    return {"best_models": best_summary, "comparison_rows": len(comp_df)}


def write_evaluation_report(comp_df: pd.DataFrame, fi_df: pd.DataFrame, best_summary: dict[str, str]) -> None:
    lines = [
        "# Machine Learning Model Evaluation Report",
        "",
        "## 1. Evaluation Methodology & Leakage Prevention",
        "- **Microsoft PdM (24h Early Warning)**: Strict chronological split (`train < 2015-10-01`, `test >= 2015-10-02` with 24h purge gap). All rolling telemetry and maintenance features are strictly causal.",
        "- **UCI AI4I 2020 (Benchmark)**: Stratified 80/20 split (`random_state=42`) on static unit records.",
        "- **MFG-005 Production Disruption & Quality Deviation**: Chronological split (`train < 2024-01-01`, `test >= 2024-01-01`) using lagged historical line KPIs and pre-shift capacity/staffing parameters.",
        "- **Anomaly Detection**: Unsupervised Isolation Forest and 3-sigma statistical detector fit strictly on normal (`failure_next_24h == 0`) training telemetry.",
        "",
        "## 2. Selected Best Models",
    ]
    for task, alg in best_summary.items():
        lines.append(f"- **{task}**: `{alg}`")

    lines.extend(
        [
            "",
            "## 3. Model Comparison Table",
            "",
            "| Task | Algorithm | Split | Accuracy | Precision | Recall | F1 | ROC-AUC | False Alarm Rate | Event Recall | Mean Lead Time (h) |",
            "|---|---|---|---:|---:|---:|---:|---:|---:|---:|---:|",
        ]
    )
    for _, row in comp_df.iterrows():
        lines.append(
            f"| `{row['task']}` | `{row['algorithm']}` | `{row['split_strategy']}` | "
            f"{row['accuracy']} | {row['precision']} | {row['recall']} | {row['f1_score']} | "
            f"{row['roc_auc']} | {row['false_alarm_rate']} | {row['event_recall']} | {row['mean_lead_time_hours']} |"
        )

    lines.extend(["", "## 4. Top Feature Importances by Task", ""])
    for task_name, grp in fi_df.groupby("task"):
        lines.append(f"### `{task_name}` (`{grp['algorithm'].iloc[0]}`)")
        lines.append("| Feature | Relative Importance |")
        lines.append("|---|---:|")
        for _, frow in grp.head(8).iterrows():
            lines.append(f"| `{frow['feature']}` | {frow['importance']:.4f} |")
        lines.append("")

    (MODELS_DIR / "evaluation_report.md").write_text("\n".join(lines), encoding="utf-8")


if __name__ == "__main__":
    print(json.dumps(run_all_training(), indent=2))
