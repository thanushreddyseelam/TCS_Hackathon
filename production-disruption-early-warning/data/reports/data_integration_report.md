# Data Integration & Lineage Report

## 1. Architecture Overview
The integration pipeline implements a 4-layer manufacturing analytics architecture without fabricating cross-factory joins:
1. **Layer 1 (`data/raw/`)**: Unmodified original datasets (`mfg005`, `microsoft_pdm`, `ai4i`).
2. **Layer 2 (`data/processed/`)**: Independently cleaned, chronologically sorted, outlier-flagged datasets.
3. **Layer 3 (`data/standardized/`)**: Source-specific tables mapped to canonical manufacturing names with `source_dataset`, `source_record_id`, `data_quality_status`, `is_synthetic`, and `feature_availability`.
4. **Layer 4 (`data/final/`)**: Unified analytics dataset and domain fact tables (`machine`, `production`, `quality`, `maintenance`, `inventory`).

## 2. Record Counts by Source
- **Total unified records**: 889,352 (31 canonical columns)
- `microsoft_pdm`: 876,100 records
- `ai4i`: 10,000 records
- `mfg005`: 3,000 records
- `synthetic_ops`: 252 records

## 3. Final Output Tables
- `unified_manufacturing_dataset.csv`: 889,352 rows
- `machine_analytics_dataset.csv`: 886,100 rows
- `production_analytics_dataset.csv`: 3,000 rows
- `quality_analytics_dataset.csv`: 13,000 rows
- `maintenance_analytics_dataset.csv`: 10,966 rows
- `inventory_analytics_dataset.csv`: 120 rows

## 4. Common Standardized vs Source-Specific Fields
- **Common fields**: `machine_id`, `machine_timestamp`, `rotational_speed`, `machine_age`, `failure_flag`, `failure_type`, `maintenance_flag`, `source_dataset`, `source_record_id`, `data_quality_status`, `is_synthetic`, `feature_availability`.
- **Microsoft PdM-specific**: `voltage`, `pressure`, `vibration`, `model`, `error_type`, `maint_comp`.
- **AI4I 2020-specific**: `machine_temperature` (air), `process_temperature`, `torque`, `tool_wear`, `product_type`, `twf/hdf/pwf/osf/rnf`.
- **MFG-005-specific**: `plant_id`, `production_line_id`, `oee_overall`, `downtime_minutes`, `production_quantity`, `defect_count`, `scrap_quantity`, `workforce_count`, `bottleneck_utilisation_pct`, cost metrics.
- **Synthetic Operations (`data/synthetic/`)**: `material_inventory.csv`, `workforce_schedule.csv`, `production_orders.csv`, `plant_operations.csv`, `supplier_records.csv`, `disruption_scenarios.csv` (all explicitly flagged `is_synthetic=True`, seed=42).

## 5. Missing-Value Profile Across Unified Schema
Overall missingness across the sparse canonical union is **48.38%** because unavailable sensors/KPIs in a source are preserved as `NaN` rather than falsely filled with `0`.

| Canonical Column | Missing % |
|---|---:|
| `source_dataset` | 0.0% |
| `source_record_id` | 0.0% |
| `entity_level` | 0.0% |
| `machine_id` | 0.0% |
| `plant_id` | 99.63% |
| `production_line_id` | 99.63% |
| `machine_timestamp` | 1.12% |
| `machine_temperature` | 98.88% |
| `process_temperature` | 98.88% |
| `rotational_speed` | 0.37% |
| `torque` | 98.88% |
| `vibration` | 1.49% |
| `pressure` | 1.49% |
| `voltage` | 1.49% |
| `tool_wear` | 98.88% |
| `machine_age` | 1.15% |
| `failure_flag` | 0.0% |
| `failure_type` | 0.0% |
| `maintenance_flag` | 1.15% |
| `downtime_minutes` | 99.66% |
| `production_quantity` | 99.63% |
| `planned_production_quantity` | 99.63% |
| `defect_count` | 99.66% |
| `scrap_quantity` | 99.66% |
| `workforce_count` | 99.63% |
| `planned_workforce_count` | 99.63% |
| `material_availability` | 99.63% |
| `oee_overall` | 99.66% |
| `data_quality_status` | 0.0% |
| `is_synthetic` | 0.0% |
| `feature_availability` | 0.0% |

## 6. Integration Limitations & Integrity Rules
- Microsoft PdM machines (`MS_M001`–`MS_M100`), AI4I units (`AI4I_U00001`–`AI4I_U10000`), and MFG-005 lines (`MFG_LINE_LINE-001`–`LINE-036`) originate from distinct environments and are **never merged across incompatible IDs or timestamps**.
- Duplicates removed across all raw sources: **0** (confirmed duplicate checks passed).
- Simulated factory operations (`SIM_M*`, inventory, workforce schedules, disruption scenarios) are anchored to `mfg005` plant/line IDs and explicitly labelled `is_synthetic=True`.