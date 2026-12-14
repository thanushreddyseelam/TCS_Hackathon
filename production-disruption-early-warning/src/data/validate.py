"""Phase 3c: Validation checks across processed, synthetic, and integrated final datasets."""

from __future__ import annotations

import json
import logging
from pathlib import Path
from typing import Any

import pandas as pd

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
)
logger = logging.getLogger(__name__)

PROJECT_ROOT = Path(__file__).resolve().parents[2]
PROCESSED_DIR = PROJECT_ROOT / "data" / "processed"
SYNTHETIC_DIR = PROJECT_ROOT / "data" / "synthetic"
FINAL_DIR = PROJECT_ROOT / "data" / "final"
REPORTS_DIR = PROJECT_ROOT / "data" / "reports"


def validate_all() -> dict[str, Any]:
    checks: dict[str, bool] = {}

    expected_processed = [
        "mfg005_cleaned.csv",
        "microsoft_telemetry_cleaned.csv",
        "microsoft_errors_cleaned.csv",
        "microsoft_failures_cleaned.csv",
        "microsoft_maintenance_cleaned.csv",
        "microsoft_machines_cleaned.csv",
        "ai4i_cleaned.csv",
    ]
    for f in expected_processed:
        p = PROCESSED_DIR / f
        checks[f"exists_processed_{f}"] = p.exists() and p.stat().st_size > 0

    expected_synthetic = [
        "material_inventory.csv",
        "workforce_schedule.csv",
        "production_orders.csv",
        "plant_operations.csv",
        "supplier_records.csv",
        "disruption_scenarios.csv",
    ]
    for f in expected_synthetic:
        p = SYNTHETIC_DIR / f
        exists = p.exists() and p.stat().st_size > 0
        checks[f"exists_synthetic_{f}"] = exists
        if exists:
            df = pd.read_csv(p)
            checks[f"synthetic_labelled_{f}"] = "is_synthetic" in df.columns and bool(df["is_synthetic"].all())

    expected_final = [
        "unified_manufacturing_dataset.csv",
        "machine_analytics_dataset.csv",
        "production_analytics_dataset.csv",
        "quality_analytics_dataset.csv",
        "maintenance_analytics_dataset.csv",
        "inventory_analytics_dataset.csv",
        "integrated_data_dictionary.csv",
    ]
    for f in expected_final:
        p = FINAL_DIR / f
        checks[f"exists_final_{f}"] = p.exists() and p.stat().st_size > 0

    # Validate no machine_id collision across sources in unified dataset
    unified = pd.read_csv(
        FINAL_DIR / "unified_manufacturing_dataset.csv",
        usecols=["source_dataset", "machine_id", "is_synthetic", "vibration", "torque"],
        low_memory=False,
    )
    sources_per_machine = unified.groupby("machine_id")["source_dataset"].nunique()
    checks["no_cross_source_machine_id_collision"] = bool((sources_per_machine == 1).all())

    # Validate missing features are NOT falsely filled with 0
    ai4i_slice = unified[unified["source_dataset"] == "ai4i"]
    ms_slice = unified[unified["source_dataset"] == "microsoft_pdm"]
    checks["ai4i_vibration_remains_nan"] = bool(ai4i_slice["vibration"].isna().all())
    checks["microsoft_torque_remains_nan"] = bool(ms_slice["torque"].isna().all())

    passed = all(checks.values())
    result = {"all_passed": passed, "total_checks": len(checks), "passed_checks": sum(checks.values()), "checks": checks}
    (REPORTS_DIR / "validation_report.json").write_text(json.dumps(result, indent=2), encoding="utf-8")
    logger.info("Validation finished: %d/%d passed", result["passed_checks"], result["total_checks"])
    return result


if __name__ == "__main__":
    res = validate_all()
    print(json.dumps(res, indent=2))
    if not res["all_passed"]:
        raise SystemExit(1)
