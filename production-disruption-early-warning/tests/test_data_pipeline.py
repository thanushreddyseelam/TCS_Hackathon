"""Tests for data preprocessing, integration integrity, and synthetic labelling."""

from __future__ import annotations

import json
from pathlib import Path

import pandas as pd

PROJECT_ROOT = Path(__file__).resolve().parents[1]


def test_processed_files_exist_and_nonempty():
    processed = PROJECT_ROOT / "data" / "processed"
    expected = [
        "mfg005_cleaned.csv",
        "microsoft_telemetry_cleaned.csv",
        "microsoft_errors_cleaned.csv",
        "microsoft_failures_cleaned.csv",
        "microsoft_maintenance_cleaned.csv",
        "microsoft_machines_cleaned.csv",
        "ai4i_cleaned.csv",
    ]
    for name in expected:
        p = processed / name
        assert p.exists(), f"Missing processed file: {name}"
        assert p.stat().st_size > 0


def test_missing_value_indicator_preserved_in_mfg005():
    df = pd.read_csv(PROJECT_ROOT / "data" / "processed" / "mfg005_cleaned.csv")
    assert "coolant_consumption_missing" in df.columns
    assert int(df["coolant_consumption_missing"].sum()) == 2340
    assert df["coolant_consumption_litres"].isna().sum() == 2340


def test_synthetic_files_explicitly_labelled():
    syn_dir = PROJECT_ROOT / "data" / "synthetic"
    for fname in [
        "material_inventory.csv",
        "workforce_schedule.csv",
        "production_orders.csv",
        "plant_operations.csv",
        "supplier_records.csv",
        "disruption_scenarios.csv",
    ]:
        df = pd.read_csv(syn_dir / fname)
        assert "is_synthetic" in df.columns
        assert bool(df["is_synthetic"].all()), f"{fname} must have is_synthetic=True on all rows"


def test_validation_report_all_passed():
    rep_path = PROJECT_ROOT / "data" / "reports" / "validation_report.json"
    rep = json.loads(rep_path.read_text(encoding="utf-8"))
    assert rep["all_passed"] is True
    assert rep["passed_checks"] == rep["total_checks"]
