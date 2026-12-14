"""Generate reproducible Jupyter notebooks (01 to 07) documenting the end-to-end pipeline."""

from __future__ import annotations

import json
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
NOTEBOOKS_DIR = PROJECT_ROOT / "notebooks"


def make_nb(title: str, cells: list[tuple[str, str]]) -> dict:
    nb_cells = [
        {
            "cell_type": "markdown",
            "metadata": {},
            "source": [f"# {title}\n"],
        }
    ]
    for kind, source in cells:
        lines = [line + "\n" for line in source.splitlines()]
        if kind == "md":
            nb_cells.append({"cell_type": "markdown", "metadata": {}, "source": lines})
        else:
            nb_cells.append(
                {
                    "cell_type": "code",
                    "execution_count": None,
                    "metadata": {},
                    "outputs": [],
                    "source": lines,
                }
            )
    return {
        "cells": nb_cells,
        "metadata": {
            "kernelspec": {"display_name": "Python 3", "language": "python", "name": "python3"},
            "language_info": {"name": "python", "version": "3.13"},
        },
        "nbformat": 4,
        "nbformat_minor": 5,
    }


def main() -> None:
    NOTEBOOKS_DIR.mkdir(parents=True, exist_ok=True)
    specs = {
        "01_dataset_inspection.ipynb": (
            "01 - Dataset Acquisition & Inspection",
            [
                ("md", "Inspects all raw CSV files from MFG-005, Microsoft PdM, and UCI AI4I 2020."),
                (
                    "code",
                    "import pandas as pd\nreport = pd.read_csv('../data/reports/dataset_inspection_report.csv')\nreport[['dataset', 'file_name', 'row_count', 'column_count', 'duplicate_rows', 'total_missing_cells']]",
                ),
            ],
        ),
        "02_data_preprocessing.ipynb": (
            "02 - Independent Data Preprocessing",
            [
                ("md", "Reviews cleaned datasets, missingness indicators, chronological sorting, and outlier flags."),
                (
                    "code",
                    "import json\nfrom pathlib import Path\nlog = json.loads(Path('../data/reports/preprocessing_log.json').read_text())\nlist(log.keys())",
                ),
            ],
        ),
        "03_dataset_integration.ipynb": (
            "03 - Multi-Layer Dataset Integration & Synthetic Operations",
            [
                ("md", "Verifies canonical Layer 3/4 outputs without cross-factory machine-to-line fabrication."),
                (
                    "code",
                    "import pandas as pd\ndd = pd.read_csv('../data/final/integrated_data_dictionary.csv')\ndd.head(15)",
                ),
            ],
        ),
        "04_exploratory_analysis.ipynb": (
            "04 - Exploratory Data Analysis",
            [
                ("md", "Analyzes OEE, downtime pareto, failure rates, and sensor distributions across sources."),
                (
                    "code",
                    "import pandas as pd\npareto = pd.read_csv('../data/raw/mfg005/downtime_pareto.csv')\nfailures = pd.read_csv('../data/processed/microsoft_failures_cleaned.csv')\nprint(pareto)\nprint(failures['failure'].value_counts())",
                ),
            ],
        ),
        "05_machine_failure_prediction.ipynb": (
            "05 - Machine Failure Prediction (Microsoft PdM & AI4I)",
            [
                ("md", "Evaluates Logistic Regression, Random Forest, and XGBoost on 24h early-warning and AI4I tasks."),
                (
                    "code",
                    "import pandas as pd\ncomp = pd.read_csv('../models/model_comparison.csv')\ncomp[comp['task'].str.contains('machine_failure')]",
                ),
            ],
        ),
        "06_disruption_prediction.ipynb": (
            "06 - Production Disruption & Quality Deviation Prediction",
            [
                ("md", "Evaluates chronological MFG-005 disruption and quality deviation models."),
                (
                    "code",
                    "import pandas as pd\ncomp = pd.read_csv('../models/model_comparison.csv')\ncomp[comp['task'].isin(['production_disruption_risk', 'quality_deviation_prediction'])]",
                ),
            ],
        ),
        "07_model_evaluation.ipynb": (
            "07 - Model Evaluation, Lead Time & Feature Importance",
            [
                ("md", "Summarizes all 12 benchmarked models and top feature importances."),
                (
                    "code",
                    "import pandas as pd\nfi = pd.read_csv('../models/feature_importance.csv')\nfi.groupby('task').head(5)",
                ),
            ],
        ),
    }

    for fname, (title, cells) in specs.items():
        nb = make_nb(title, cells)
        (NOTEBOOKS_DIR / fname).write_text(json.dumps(nb, indent=2), encoding="utf-8")
    print(f"Generated {len(specs)} notebooks in {NOTEBOOKS_DIR}")


if __name__ == "__main__":
    main()
