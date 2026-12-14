"""Phase 3b: Reproducible synthetic operational data generator (explicitly labelled is_synthetic=True)."""

from __future__ import annotations

import json
import logging
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
)
logger = logging.getLogger(__name__)

PROJECT_ROOT = Path(__file__).resolve().parents[2]
PROCESSED_DIR = PROJECT_ROOT / "data" / "processed"
SYNTHETIC_DIR = PROJECT_ROOT / "data" / "synthetic"
REPORTS_DIR = PROJECT_ROOT / "data" / "reports"

RANDOM_SEED = 42


def generate_all_synthetic(seed: int = RANDOM_SEED) -> dict[str, Any]:
    rng = np.random.default_rng(seed)
    SYNTHETIC_DIR.mkdir(parents=True, exist_ok=True)

    mfg_path = PROCESSED_DIR / "mfg005_cleaned.csv"
    mfg_df = pd.read_csv(mfg_path)
    line_meta = (
        mfg_df[["line_id", "plant_id", "product_family", "line_type", "designed_cycle_time_seconds"]]
        .drop_duplicates(subset=["line_id"])
        .sort_values("line_id")
        .reset_index(drop=True)
    )
    lines = line_meta["line_id"].tolist()
    plants = sorted(line_meta["plant_id"].unique().tolist())

    # 1. Supplier Records
    categories = [
        "Alloy Steel",
        "Precision Bearings",
        "Electronic Controllers",
        "Polymer Resins",
        "Packaging Film",
        "Hydraulic Seals",
    ]
    supplier_rows: list[dict[str, Any]] = []
    for idx in range(1, 19):
        cat = categories[(idx - 1) % len(categories)]
        reliability = round(float(rng.uniform(0.72, 0.99)), 3)
        avg_delay = round(float(max(0.0, (1.0 - reliability) * 14.0 + rng.normal(0.5, 0.4))), 2)
        supplier_rows.append(
            {
                "supplier_id": f"SUP-{idx:03d}",
                "supplier_name": f"{cat.split()[0]} Industrial Supply #{idx}",
                "material_category": cat,
                "delivery_reliability": reliability,
                "average_delay_days": avg_delay,
                "lead_time_days": int(rng.integers(3, 21)),
                "is_synthetic": True,
                "synthetic_seed": seed,
            }
        )
    suppliers_df = pd.DataFrame(supplier_rows)
    suppliers_df.to_csv(SYNTHETIC_DIR / "supplier_records.csv", index=False)

    # 2. Material Inventory
    material_names = [
        ("MAT-101", "Cold-Rolled Steel Sheet", "Alloy Steel", 42.5),
        ("MAT-102", "CNC Carbide Inserts", "Alloy Steel", 18.0),
        ("MAT-201", "SKF Precision Roller Bearing", "Precision Bearings", 64.0),
        ("MAT-202", "Linear Guide Carriage", "Precision Bearings", 115.0),
        ("MAT-301", "PLC I/O Module 24V", "Electronic Controllers", 185.0),
        ("MAT-302", "Optical Proximity Sensor", "Electronic Controllers", 52.0),
        ("MAT-401", "Medical-Grade HDPE Resin", "Polymer Resins", 29.5),
        ("MAT-402", "Thermal Silicone Compound", "Polymer Resins", 36.0),
        ("MAT-501", "Barrier Sterile Film Roll", "Packaging Film", 24.0),
        ("MAT-502", "Corrugated Export Carton", "Packaging Film", 4.5),
        ("MAT-601", "Viton High-Temp O-Ring Kit", "Hydraulic Seals", 19.0),
        ("MAT-602", "Synthetic Hydraulic Fluid 20L", "Hydraulic Seals", 78.0),
    ]
    base_date = datetime(2026, 12, 1)
    inv_rows: list[dict[str, Any]] = []
    for i in range(120):
        mat_id, mat_name, mat_cat, unit_cost = material_names[i % len(material_names)]
        line_row = line_meta.iloc[i % len(line_meta)]
        sup_choices = suppliers_df[suppliers_df["material_category"] == mat_cat]
        sup = sup_choices.iloc[int(rng.integers(0, len(sup_choices)))]
        required_qty = int(rng.integers(200, 1400))
        reorder_level = int(round(required_qty * rng.uniform(0.45, 0.70)))
        # ~22% shortage probability for realistic early warnings
        if rng.random() < 0.22:
            avail_qty = int(round(required_qty * rng.uniform(0.30, 0.88)))
        else:
            avail_qty = int(round(required_qty * rng.uniform(1.02, 2.10)))
        expected_dt = base_date + timedelta(days=int(rng.integers(0, 14)))
        delay_days = int(round(max(0.0, sup["average_delay_days"] + rng.normal(0.0, 1.2))))
        actual_dt = expected_dt + timedelta(days=delay_days)
        shortage_flag = int(avail_qty < required_qty)
        inv_rows.append(
            {
                "inventory_record_id": f"INV-{i+1:04d}",
                "material_id": f"{mat_id}-{i // len(material_names) + 1:02d}",
                "material_name": mat_name,
                "material_category": mat_cat,
                "plant_id": line_row["plant_id"],
                "production_line_id": line_row["line_id"],
                "available_quantity": avail_qty,
                "required_quantity": required_qty,
                "reorder_level": reorder_level,
                "unit_cost_usd": unit_cost,
                "supplier_id": sup["supplier_id"],
                "expected_delivery_date": expected_dt.strftime("%Y-%m-%d"),
                "actual_delivery_date": actual_dt.strftime("%Y-%m-%d"),
                "delivery_delay_days": delay_days,
                "material_shortage_flag": shortage_flag,
                "is_synthetic": True,
                "synthetic_seed": seed,
            }
        )
    inventory_df = pd.DataFrame(inv_rows)
    inventory_df.to_csv(SYNTHETIC_DIR / "material_inventory.csv", index=False)

    # 3. Workforce & Shift Schedules
    wf_rows: list[dict[str, Any]] = []
    shift_windows = [(1, "06:00", "14:00"), (2, "14:00", "22:00"), (3, "22:00", "06:00")]
    emp_counter = 1
    for day_offset in range(14):
        s_date = (base_date + timedelta(days=day_offset)).strftime("%Y-%m-%d")
        for idx, line_row in line_meta.iterrows():
            s_num, s_start, s_end = shift_windows[(day_offset + idx) % 3]
            planned = int(rng.integers(6, 20))
            absent = int(rng.binomial(planned, rng.uniform(0.02, 0.22)))
            available = max(1, planned - absent)
            overtime = round(float(max(0.0, (planned - available) * rng.uniform(0.5, 2.0))), 2)
            wf_rows.append(
                {
                    "schedule_id": f"SCH-{day_offset+1:02d}-{idx+1:03d}",
                    "employee_id": f"EMP-TEAM-{emp_counter:04d}",
                    "plant_id": line_row["plant_id"],
                    "production_line_id": line_row["line_id"],
                    "shift_id": f"SH-{s_date.replace('-', '')}-S{s_num}",
                    "shift_date": s_date,
                    "shift_number": s_num,
                    "shift_start": f"{s_date} {s_start}:00",
                    "shift_end": f"{s_date} {s_end}:00",
                    "planned_workforce": planned,
                    "available_workforce": available,
                    "absenteeism_count": absent,
                    "overtime_hours": overtime,
                    "workforce_shortage_flag": int(available < planned * 0.85),
                    "is_synthetic": True,
                    "synthetic_seed": seed,
                }
            )
            emp_counter += 1
    workforce_df = pd.DataFrame(wf_rows)
    workforce_df.to_csv(SYNTHETIC_DIR / "workforce_schedule.csv", index=False)

    # 4. Production Orders
    priorities = ["CRITICAL", "HIGH", "MEDIUM", "LOW"]
    order_rows: list[dict[str, Any]] = []
    for i in range(180):
        line_row = line_meta.iloc[i % len(line_meta)]
        planned_qty = int(rng.integers(250, 3200))
        completion_ratio = float(rng.uniform(0.55, 1.03))
        actual_qty = int(min(planned_qty, round(planned_qty * completion_ratio)))
        priority = str(rng.choice(priorities, p=[0.18, 0.32, 0.35, 0.15]))
        deadline_dt = base_date + timedelta(days=int(rng.integers(1, 20)))
        if actual_qty >= planned_qty:
            status = "COMPLETED"
        elif completion_ratio < 0.78:
            status = "AT_RISK"
        else:
            status = "IN_PROGRESS"
        order_rows.append(
            {
                "order_id": f"ORD-{2026000 + i + 1}",
                "plant_id": line_row["plant_id"],
                "production_line_id": line_row["line_id"],
                "product_family": line_row["product_family"],
                "planned_quantity": planned_qty,
                "actual_quantity": actual_qty,
                "priority": priority,
                "deadline": deadline_dt.strftime("%Y-%m-%d"),
                "completion_status": status,
                "unit_revenue_usd": round(float(rng.uniform(35.0, 280.0)), 2),
                "is_synthetic": True,
                "synthetic_seed": seed,
            }
        )
    orders_df = pd.DataFrame(order_rows)
    orders_df.to_csv(SYNTHETIC_DIR / "production_orders.csv", index=False)

    # 5. Plant Operations (explicitly synthetic machine-to-line simulation using SIM_M* IDs)
    plant_ops_rows: list[dict[str, Any]] = []
    for idx, line_row in line_meta.iterrows():
        cap = int(round(480.0 * 60.0 / max(8.0, float(line_row["designed_cycle_time_seconds"]))))
        for day_offset in range(7):
            s_date = (base_date + timedelta(days=day_offset)).strftime("%Y-%m-%d")
            target = int(round(cap * rng.uniform(0.80, 0.98)))
            health = round(float(rng.uniform(45.0, 98.0)), 2)
            actual = int(round(target * (0.65 + 0.35 * (health / 100.0)) * rng.uniform(0.92, 1.03)))
            disrupted = int(health < 65.0 or actual < target * 0.80)
            plant_ops_rows.append(
                {
                    "operation_id": f"OPS-{idx+1:03d}-D{day_offset+1}",
                    "plant_id": line_row["plant_id"],
                    "production_line_id": line_row["line_id"],
                    "machine_id": f"SIM_M{idx+1:03d}",
                    "shift_date": s_date,
                    "line_capacity": cap,
                    "target_production": target,
                    "actual_production": actual,
                    "machine_health_index": health,
                    "disruption_flag": disrupted,
                    "is_synthetic": True,
                    "synthetic_seed": seed,
                }
            )
    plant_ops_df = pd.DataFrame(plant_ops_rows)
    plant_ops_df.to_csv(SYNTHETIC_DIR / "plant_operations.csv", index=False)

    # 6. Disruption Scenarios (all 8 scenario types from Section 6)
    scenario_defs = [
        (1, "machine_failure", "Critical spindle & hydraulic failure event", 0.92, 145.0, 318.5, 68.0, 1.0, 1.0, 0.045, 1.25),
        (2, "increasing_machine_temperature", "Thermal drift exceeding process threshold", 0.76, 48.0, 324.2, 42.0, 1.0, 0.95, 0.025, 1.10),
        (3, "abnormal_vibration", "Bearing imbalance causing high RMS vibration", 0.81, 62.0, 313.5, 74.5, 1.0, 0.94, 0.030, 1.08),
        (4, "material_shortage", "Critical component stockout & supplier delay", 0.78, 95.0, 309.8, 34.0, 0.42, 0.96, 0.012, 1.05),
        (5, "workforce_shortage", "Shift absenteeism dropping staffing below minimum", 0.72, 70.0, 309.5, 33.0, 0.98, 0.58, 0.018, 1.02),
        (6, "quality_defect_increase", "SPC drift driving scrap and rework spike", 0.74, 55.0, 315.4, 48.0, 0.96, 0.94, 0.088, 1.06),
        (7, "unexpected_demand_increase", "Rush OEM order overloading bottleneck station", 0.69, 40.0, 314.0, 44.0, 0.86, 0.84, 0.022, 1.48),
        (8, "multiple_simultaneous_disruptions", "Combined thermal spike, material shortage & absenteeism", 0.96, 190.0, 326.0, 79.0, 0.38, 0.55, 0.095, 1.42),
    ]
    scen_rows: list[dict[str, Any]] = []
    for rep in range(15):
        for sc_id, sc_type, desc, base_risk, dt_min, proc_temp, vib, mat_ratio, wf_ratio, defect_rate, demand_ratio in scenario_defs:
            line_row = line_meta.iloc[(rep * 8 + sc_id) % len(line_meta)]
            scen_rows.append(
                {
                    "scenario_record_id": f"SCN-{sc_id:02d}-{rep+1:02d}",
                    "scenario_type_id": sc_id,
                    "scenario_type": sc_type,
                    "description": desc,
                    "plant_id": line_row["plant_id"],
                    "production_line_id": line_row["line_id"],
                    "machine_id": f"SIM_M{((rep * 8 + sc_id) % len(line_meta)) + 1:03d}",
                    "process_temperature_k": round(float(proc_temp + rng.normal(0, 1.2)), 2),
                    "vibration_rms": round(float(max(12.0, vib + rng.normal(0, 3.5))), 2),
                    "material_availability_ratio": round(float(np.clip(mat_ratio + rng.normal(0, 0.04), 0.1, 1.5)), 3),
                    "workforce_availability_ratio": round(float(np.clip(wf_ratio + rng.normal(0, 0.04), 0.3, 1.1)), 3),
                    "defect_rate": round(float(max(0.001, defect_rate + rng.normal(0, 0.005))), 4),
                    "demand_pressure_ratio": round(float(max(0.7, demand_ratio + rng.normal(0, 0.05))), 3),
                    "expected_downtime_minutes": round(float(max(5.0, dt_min + rng.normal(0, 10.0))), 1),
                    "disruption_probability": round(float(np.clip(base_risk + rng.normal(0, 0.04), 0.05, 0.99)), 3),
                    "disruption_flag": 1,
                    "is_synthetic": True,
                    "synthetic_seed": seed,
                }
            )
    scenarios_df = pd.DataFrame(scen_rows)
    scenarios_df.to_csv(SYNTHETIC_DIR / "disruption_scenarios.csv", index=False)

    summary = {
        "seed": seed,
        "files": {
            "supplier_records.csv": len(suppliers_df),
            "material_inventory.csv": len(inventory_df),
            "workforce_schedule.csv": len(workforce_df),
            "production_orders.csv": len(orders_df),
            "plant_operations.csv": len(plant_ops_df),
            "disruption_scenarios.csv": len(scenarios_df),
        },
        "plants_anchored": len(plants),
        "lines_anchored": len(lines),
    }
    logger.info("Synthetic generation complete: %s", summary["files"])
    return summary


if __name__ == "__main__":
    print(json.dumps(generate_all_synthetic(), indent=2))
