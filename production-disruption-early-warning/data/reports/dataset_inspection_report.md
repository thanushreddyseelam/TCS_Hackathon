# Dataset Inspection & Quality Report

This report summarizes all raw CSV files acquired and inspected from the three source datasets.

## Dataset: `mfg005` (5 CSV file(s))

### `bottleneck_analysis_report.csv`
- **Path**: `C:\Users\THANUSH REDDY\Downloads\TCS_HACKATHON\production-disruption-early-warning\data\raw\mfg005\bottleneck_analysis_report.csv`
- **Rows**: 235 | **Columns**: 5
- **Encoding**: `utf-8` | **Delimiter**: `','` | **Duplicate rows**: 0
- **Missing cells**: 0 | **Invalid timestamps**: 0 | **IQR outliers**: 17

| Column | Dtype | Missing | Unique | Min | Max | Outliers |
|---|---|---:|---:|---|---|---:|
| `line_id` | `str` | 0 (0.0%) | 36 | None | None | 0 |
| `bottleneck_station_id` | `str` | 0 (0.0%) | 20 | None | None | 0 |
| `count` | `int64` | 0 (0.0%) | 42 | 1.0 | 80.0 | 14 |
| `avg_utilisation` | `float64` | 0 (0.0%) | 229 | 89.884875 | 99.90000000000002 | 0 |
| `avg_oee` | `float64` | 0 (0.0%) | 235 | 0.4508 | 0.7918571428571429 | 3 |

### `downtime_pareto.csv`
- **Path**: `C:\Users\THANUSH REDDY\Downloads\TCS_HACKATHON\production-disruption-early-warning\data\raw\mfg005\downtime_pareto.csv`
- **Rows**: 6 | **Columns**: 3
- **Encoding**: `utf-8` | **Delimiter**: `','` | **Duplicate rows**: 0
- **Missing cells**: 0 | **Invalid timestamps**: 0 | **IQR outliers**: 1

| Column | Dtype | Missing | Unique | Min | Max | Outliers |
|---|---|---:|---:|---|---|---:|
| `category` | `str` | 0 (0.0%) | 6 | None | None | 0 |
| `total_minutes` | `float64` | 0 (0.0%) | 6 | 6751.3 | 91668.1 | 1 |
| `cumulative_pct` | `float64` | 0 (0.0%) | 6 | 49.483000695810084 | 100.0 | 0 |

### `mfg005_synthetic_line_performance.csv`
- **Path**: `C:\Users\THANUSH REDDY\Downloads\TCS_HACKATHON\production-disruption-early-warning\data\raw\mfg005\mfg005_synthetic_line_performance.csv`
- **Rows**: 3,000 | **Columns**: 118
- **Encoding**: `utf-8` | **Delimiter**: `','` | **Duplicate rows**: 0
- **Missing cells**: 2,340 | **Invalid timestamps**: 0 | **IQR outliers**: 8,123

| Column | Dtype | Missing | Unique | Min | Max | Outliers |
|---|---|---:|---:|---|---|---:|
| `line_id` | `str` | 0 (0.0%) | 36 | None | None | 0 |
| `plant_id` | `str` | 0 (0.0%) | 10 | None | None | 0 |
| `work_center_id` | `str` | 0 (0.0%) | 49 | None | None | 0 |
| `shift_id` | `str` | 0 (0.0%) | 2882 | None | None | 0 |
| `shift_date` | `str` | 0 (0.0%) | 1485 | 2020-01-01T00:00:00 | 2024-12-30T00:00:00 | 0 |
| `shift_number` | `int64` | 0 (0.0%) | 3 | 1.0 | 3.0 | 0 |
| `shift_duration_minutes` | `float64` | 0 (0.0%) | 594 | 420.0 | 480.0 | 0 |
| `product_id` | `str` | 0 (0.0%) | 2914 | None | None | 0 |
| `product_family` | `str` | 0 (0.0%) | 6 | None | None | 0 |
| `production_order_id` | `str` | 0 (0.0%) | 2991 | None | None | 0 |
| `line_type` | `str` | 0 (0.0%) | 9 | None | None | 0 |
| `automation_level` | `str` | 0 (0.0%) | 5 | None | None | 0 |
| `number_of_stations` | `int64` | 0 (0.0%) | 11 | 1.0 | 20.0 | 0 |
| `line_configuration` | `str` | 0 (0.0%) | 6 | None | None | 0 |
| `plant_location` | `str` | 0 (0.0%) | 12 | None | None | 0 |
| `industry_sector` | `str` | 0 (0.0%) | 6 | None | None | 0 |
| `takt_time_seconds` | `float64` | 0 (0.0%) | 36 | 6.4 | 354.2 | 0 |
| `designed_cycle_time_seconds` | `float64` | 0 (0.0%) | 36 | 6.6 | 290.9 | 0 |
| `actual_cycle_time_avg_seconds` | `float64` | 0 (0.0%) | 2973 | 6.844 | 531.803 | 21 |
| `actual_cycle_time_std_seconds` | `float64` | 0 (0.0%) | 2714 | 0.391 | 144.252 | 429 |
| `actual_cycle_time_min_seconds` | `float64` | 0 (0.0%) | 2736 | 5.85 | 497.68 | 20 |
| `actual_cycle_time_max_seconds` | `float64` | 0 (0.0%) | 2881 | 9.71 | 1503.71 | 88 |
| `cycle_time_percentile_p50` | `float64` | 0 (0.0%) | 2769 | 6.73 | 562.89 | 20 |
| `cycle_time_percentile_p95` | `float64` | 0 (0.0%) | 2781 | 8.2 | 769.82 | 82 |
| `cycle_time_cov` | `float64` | 0 (0.0%) | 9 | 0.03 | 0.271 | 27 |
| `bottleneck_station_id` | `str` | 0 (0.0%) | 20 | None | None | 0 |
| `bottleneck_cycle_time_seconds` | `float64` | 0 (0.0%) | 2773 | 7.38 | 618.49 | 31 |
| `bottleneck_utilisation_pct` | `float64` | 0 (0.0%) | 968 | 77.15 | 99.9 | 29 |
| `secondary_bottleneck_station_id` | `str` | 0 (0.0%) | 20 | None | None | 0 |
| `cycle_time_loss_seconds` | `float64` | 0 (0.0%) | 1398 | 0.0 | 519.37 | 17 |
| `planned_production_quantity` | `int64` | 0 (0.0%) | 1121 | 86.0 | 4356.0 | 347 |
| `actual_production_quantity` | `int64` | 0 (0.0%) | 1078 | 18.0 | 3780.0 | 282 |
| `good_units_produced` | `int64` | 0 (0.0%) | 1069 | 17.0 | 3776.0 | 280 |
| `defective_units_produced` | `int64` | 0 (0.0%) | 14 | 1.0 | 30.0 | 0 |
| `scrap_units` | `int64` | 0 (0.0%) | 11 | 0.0 | 17.0 | 0 |
| `rework_units` | `int64` | 0 (0.0%) | 11 | 1.0 | 14.0 | 0 |
| `throughput_rate_actual_uph` | `float64` | 0 (0.0%) | 2594 | 6.64 | 525.92 | 303 |
| `throughput_rate_design_uph` | `float64` | 0 (0.0%) | 36 | 12.38 | 545.45 | 347 |
| `throughput_rate_ratio` | `float64` | 0 (0.0%) | 1902 | 0.5332 | 0.9966 | 102 |
| `rolled_throughput_yield_pct` | `float64` | 0 (0.0%) | 1747 | 91.8434 | 99.99 | 240 |
| `total_parts_processed` | `int64` | 0 (0.0%) | 1072 | 18.0 | 3781.0 | 282 |
| `wip_queue_avg_units` | `float64` | 0 (0.0%) | 92 | 0.0 | 13.9 | 147 |
| `wip_queue_max_units` | `int64` | 0 (0.0%) | 32 | 0.0 | 40.0 | 203 |
| `output_variance_pct` | `float64` | 0 (0.0%) | 2184 | -96.94 | -2.91 | 31 |
| `units_per_operator_hour` | `float64` | 0 (0.0%) | 1479 | 0.12 | 485.03 | 362 |
| `planned_production_time_minutes` | `float64` | 0 (0.0%) | 694 | 379.8 | 480.0 | 13 |
| `available_time_minutes` | `float64` | 0 (0.0%) | 1489 | 110.8 | 479.4 | 94 |
| `oee_availability` | `float64` | 0 (0.0%) | 1890 | 0.261 | 1.0 | 103 |
| `oee_performance` | `float64` | 0 (0.0%) | 2123 | 0.0762 | 1.0 | 41 |
| `oee_quality` | `float64` | 0 (0.0%) | 185 | 0.9 | 0.9997 | 60 |
| `oee_overall` | `float64` | 0 (0.0%) | 2277 | 0.0296 | 0.9988 | 28 |
| `teep_pct` | `float64` | 0 (0.0%) | 1314 | 0.91 | 30.5 | 33 |
| `loading_pct` | `float64` | 0 (0.0%) | 508 | 26.38 | 33.33 | 13 |
| `availability_loss_minutes` | `float64` | 0 (0.0%) | 1304 | 0.0 | 330.1 | 105 |
| `performance_loss_units` | `float64` | 0 (0.0%) | 1839 | 0.0 | 1785.7 | 245 |
| `quality_loss_units` | `int64` | 0 (0.0%) | 14 | 1.0 | 30.0 | 0 |
| `six_big_losses_breakdown` | `str` | 0 (0.0%) | 6 | None | None | 0 |
| `oee_benchmark_class` | `str` | 0 (0.0%) | 4 | None | None | 0 |
| `oee_loss_primary_driver` | `str` | 0 (0.0%) | 3 | None | None | 0 |
| `changeover_time_minutes` | `float64` | 0 (0.0%) | 803 | 0.0 | 179.6 | 162 |
| `changeover_count` | `int64` | 0 (0.0%) | 5 | 0.0 | 4.0 | 0 |
| `downtime_unplanned_minutes` | `float64` | 0 (0.0%) | 1309 | 0.0 | 330.1 | 105 |
| `downtime_planned_minutes` | `float64` | 0 (0.0%) | 170 | 0.0 | 44.7 | 0 |
| `downtime_event_count` | `int64` | 0 (0.0%) | 14 | 0.0 | 13.0 | 30 |
| `mtbf_minutes` | `float64` | 0 (0.0%) | 1319 | 34.7 | 479.8 | 341 |
| `mttr_minutes` | `float64` | 0 (0.0%) | 417 | 0.0 | 138.0 | 117 |
| `largest_downtime_event_minutes` | `float64` | 0 (0.0%) | 735 | 0.0 | 299.9429698572895 | 163 |
| `equipment_failure_flag` | `str` | 0 (0.0%) | 2 | None | None | 0 |
| `downtime_category_mechanical` | `float64` | 0 (0.0%) | 874 | 0.0 | 307.0 | 118 |
| `downtime_category_electrical` | `float64` | 0 (0.0%) | 510 | 0.0 | 128.5 | 114 |
| `downtime_category_tooling` | `float64` | 0 (0.0%) | 361 | 0.0 | 94.1 | 132 |
| `downtime_category_material` | `float64` | 0 (0.0%) | 257 | 0.0 | 47.2 | 149 |
| `downtime_category_operator` | `float64` | 0 (0.0%) | 185 | 0.0 | 49.4 | 325 |
| `downtime_category_quality_hold` | `float64` | 0 (0.0%) | 326 | 0.0 | 99.5 | 0 |
| `planned_maintenance_flag` | `str` | 0 (0.0%) | 2 | None | None | 0 |
| `maintenance_type_last` | `str` | 0 (0.0%) | 4 | None | None | 0 |
| `equipment_age_years` | `float64` | 0 (0.0%) | 35 | 1.3 | 33.4 | 0 |
| `equipment_condition_score` | `float64` | 0 (0.0%) | 75 | 2.0 | 9.9 | 57 |
| `operator_headcount_planned` | `int64` | 0 (0.0%) | 24 | 1.0 | 24.0 | 0 |
| `operator_headcount_actual` | `int64` | 0 (0.0%) | 23 | 1.0 | 23.0 | 0 |
| `operator_utilisation_pct` | `float64` | 0 (0.0%) | 351 | 60.0 | 95.0 | 0 |
| `operator_skill_level_avg` | `str` | 0 (0.0%) | 5 | None | None | 0 |
| `absenteeism_rate_pct` | `float64` | 0 (0.0%) | 243 | 0.0 | 25.0 | 13 |
| `overtime_hours` | `float64` | 0 (0.0%) | 21 | 0.0 | 2.0 | 0 |
| `ergonomic_incident_flag` | `str` | 0 (0.0%) | 2 | None | None | 0 |
| `operator_variance_flag` | `str` | 0 (0.0%) | 2 | None | None | 0 |
| `cross_training_ratio_pct` | `float64` | 0 (0.0%) | 784 | 10.0 | 90.0 | 0 |
| `shift_supervisor_id` | `str` | 0 (0.0%) | 199 | None | None | 0 |
| `defect_rate_ppm` | `float64` | 0 (0.0%) | 1822 | 22.0 | 81566.0 | 240 |
| `sigma_level` | `float64` | 0 (0.0%) | 200 | 2.89 | 6.0 | 38 |
| `cpk_primary_characteristic` | `float64` | 0 (0.0%) | 78 | 0.5 | 1.8 | 35 |
| `cp_primary_characteristic` | `float64` | 0 (0.0%) | 89 | 0.54 | 1.52 | 16 |
| `primary_defect_type` | `str` | 0 (0.0%) | 3 | None | None | 0 |
| `secondary_defect_type` | `str` | 0 (0.0%) | 5 | None | None | 0 |
| `inspection_method` | `str` | 0 (0.0%) | 3 | None | None | 0 |
| `spc_control_chart_flag` | `str` | 0 (0.0%) | 2 | None | None | 0 |
| `control_chart_out_of_control` | `str` | 0 (0.0%) | 2 | None | None | 0 |
| `quality_alert_issued` | `str` | 0 (0.0%) | 2 | None | None | 0 |
| `customer_complaint_flag` | `str` | 0 (0.0%) | 2 | None | None | 0 |
| `first_pass_yield_pct` | `float64` | 0 (0.0%) | 1747 | 91.8434 | 99.99 | 240 |
| `right_first_time_pct` | `float64` | 0 (0.0%) | 2859 | 89.9667 | 99.9868 | 6 |
| `energy_consumption_kwh` | `float64` | 0 (0.0%) | 2655 | 0.9 | 3212.8 | 100 |
| `energy_per_good_unit_kwh` | `float64` | 0 (0.0%) | 2138 | 0.01 | 5.446 | 0 |
| `peak_demand_kw` | `float64` | 0 (0.0%) | 1832 | 0.2 | 826.7 | 112 |
| `compressed_air_consumption_m3` | `float64` | 0 (0.0%) | 1283 | 0.0 | 434.7 | 174 |
| `coolant_consumption_litres` | `float64` | 2340 (78.0%) | 258 | 3.5 | 56.3 | 11 |
| `energy_efficiency_score` | `float64` | 0 (0.0%) | 43 | 5.8 | 10.0 | 27 |
| `carbon_footprint_kg_co2` | `float64` | 0 (0.0%) | 2259 | 0.4 | 1349.4 | 100 |
| `direct_labour_cost_usd` | `float64` | 0 (0.0%) | 2993 | 130.36 | 10840.87 | 8 |
| `overhead_cost_usd` | `float64` | 0 (0.0%) | 2994 | 121.28 | 24633.11 | 71 |
| `material_cost_per_unit_usd` | `float64` | 0 (0.0%) | 2468 | 1.32 | 201.05 | 92 |
| `scrap_cost_usd` | `float64` | 0 (0.0%) | 232 | 0.0 | 278.91 | 0 |
| `rework_cost_usd` | `float64` | 0 (0.0%) | 1547 | 0.52 | 92.97 | 120 |
| `downtime_cost_per_minute_usd` | `int64` | 0 (0.0%) | 6 | 80.0 | 300.0 | 0 |
| `total_downtime_cost_usd` | `float64` | 0 (0.0%) | 1785 | 0.0 | 82057.59 | 141 |
| `cost_of_poor_quality_usd` | `float64` | 0 (0.0%) | 2980 | 0.66 | 16416.06 | 144 |
| `value_added_ratio_pct` | `float64` | 0 (0.0%) | 500 | 25.0 | 75.0 | 0 |
| `production_cost_per_unit_usd` | `float64` | 0 (0.0%) | 2997 | 3.0716 | 1102.1339 | 197 |

### `oee_summary_by_line.csv`
- **Path**: `C:\Users\THANUSH REDDY\Downloads\TCS_HACKATHON\production-disruption-early-warning\data\raw\mfg005\oee_summary_by_line.csv`
- **Rows**: 36 | **Columns**: 9
- **Encoding**: `utf-8` | **Delimiter**: `','` | **Duplicate rows**: 0
- **Missing cells**: 0 | **Invalid timestamps**: 0 | **IQR outliers**: 1

| Column | Dtype | Missing | Unique | Min | Max | Outliers |
|---|---|---:|---:|---|---|---:|
| `line_id` | `str` | 0 (0.0%) | 36 | None | None | 0 |
| `product_family` | `str` | 0 (0.0%) | 6 | None | None | 0 |
| `automation_level` | `str` | 0 (0.0%) | 5 | None | None | 0 |
| `oee_mean` | `float64` | 0 (0.0%) | 36 | 0.5779662921348314 | 0.7354924050632912 | 0 |
| `oee_std` | `float64` | 0 (0.0%) | 36 | 0.11608507143265154 | 0.16345086157421318 | 0 |
| `availability_mean` | `float64` | 0 (0.0%) | 36 | 0.7747147727272726 | 0.9421303797468356 | 0 |
| `performance_mean` | `float64` | 0 (0.0%) | 36 | 0.7313363636363637 | 0.7876417582417582 | 1 |
| `quality_mean` | `float64` | 0 (0.0%) | 36 | 0.9822961538461539 | 0.9992645569620253 | 0 |
| `shifts` | `int64` | 0 (0.0%) | 20 | 69.0 | 101.0 | 0 |

### `throughput_vs_takt.csv`
- **Path**: `C:\Users\THANUSH REDDY\Downloads\TCS_HACKATHON\production-disruption-early-warning\data\raw\mfg005\throughput_vs_takt.csv`
- **Rows**: 3,000 | **Columns**: 11
- **Encoding**: `utf-8` | **Delimiter**: `','` | **Duplicate rows**: 0
- **Missing cells**: 0 | **Invalid timestamps**: 0 | **IQR outliers**: 1,209

| Column | Dtype | Missing | Unique | Min | Max | Outliers |
|---|---|---:|---:|---|---|---:|
| `line_id` | `str` | 0 (0.0%) | 36 | None | None | 0 |
| `shift_date` | `str` | 0 (0.0%) | 1485 | 2020-01-01T00:00:00 | 2024-12-30T00:00:00 | 0 |
| `shift_number` | `int64` | 0 (0.0%) | 3 | 1.0 | 3.0 | 0 |
| `takt_time_seconds` | `float64` | 0 (0.0%) | 36 | 6.4 | 354.2 | 0 |
| `designed_cycle_time_seconds` | `float64` | 0 (0.0%) | 36 | 6.6 | 290.9 | 0 |
| `actual_cycle_time_avg_seconds` | `float64` | 0 (0.0%) | 2973 | 6.844 | 531.803 | 21 |
| `throughput_rate_actual_uph` | `float64` | 0 (0.0%) | 2594 | 6.64 | 525.92 | 303 |
| `throughput_rate_design_uph` | `float64` | 0 (0.0%) | 36 | 12.38 | 545.45 | 347 |
| `output_variance_pct` | `float64` | 0 (0.0%) | 2184 | -96.94 | -2.91 | 31 |
| `takt_uph` | `float64` | 0 (0.0%) | 36 | 10.163749294184077 | 562.5 | 247 |
| `throughput_vs_takt_gap` | `float64` | 0 (0.0%) | 2902 | -255.2 | 43.667272727272746 | 260 |

## Dataset: `microsoft_pdm` (5 CSV file(s))

### `PdM_errors.csv`
- **Path**: `C:\Users\THANUSH REDDY\Downloads\TCS_HACKATHON\production-disruption-early-warning\data\raw\microsoft_pdm\PdM_errors.csv`
- **Rows**: 3,919 | **Columns**: 3
- **Encoding**: `utf-8` | **Delimiter**: `','` | **Duplicate rows**: 0
- **Missing cells**: 0 | **Invalid timestamps**: 0 | **IQR outliers**: 0

| Column | Dtype | Missing | Unique | Min | Max | Outliers |
|---|---|---:|---:|---|---|---:|
| `datetime` | `str` | 0 (0.0%) | 2720 | 2015-01-01T06:00:00 | 2016-01-01T05:00:00 | 0 |
| `machineID` | `int64` | 0 (0.0%) | 100 | 1.0 | 100.0 | 0 |
| `errorID` | `str` | 0 (0.0%) | 5 | None | None | 0 |

### `PdM_failures.csv`
- **Path**: `C:\Users\THANUSH REDDY\Downloads\TCS_HACKATHON\production-disruption-early-warning\data\raw\microsoft_pdm\PdM_failures.csv`
- **Rows**: 761 | **Columns**: 3
- **Encoding**: `utf-8` | **Delimiter**: `','` | **Duplicate rows**: 0
- **Missing cells**: 0 | **Invalid timestamps**: 0 | **IQR outliers**: 0

| Column | Dtype | Missing | Unique | Min | Max | Outliers |
|---|---|---:|---:|---|---|---:|
| `datetime` | `str` | 0 (0.0%) | 302 | 2015-01-02T03:00:00 | 2015-12-31T06:00:00 | 0 |
| `machineID` | `int64` | 0 (0.0%) | 98 | 1.0 | 100.0 | 0 |
| `failure` | `str` | 0 (0.0%) | 4 | None | None | 0 |

### `PdM_machines.csv`
- **Path**: `C:\Users\THANUSH REDDY\Downloads\TCS_HACKATHON\production-disruption-early-warning\data\raw\microsoft_pdm\PdM_machines.csv`
- **Rows**: 100 | **Columns**: 3
- **Encoding**: `utf-8` | **Delimiter**: `','` | **Duplicate rows**: 0
- **Missing cells**: 0 | **Invalid timestamps**: 0 | **IQR outliers**: 0

| Column | Dtype | Missing | Unique | Min | Max | Outliers |
|---|---|---:|---:|---|---|---:|
| `machineID` | `int64` | 0 (0.0%) | 100 | 1.0 | 100.0 | 0 |
| `model` | `str` | 0 (0.0%) | 4 | None | None | 0 |
| `age` | `int64` | 0 (0.0%) | 20 | 0.0 | 20.0 | 0 |

### `PdM_maint.csv`
- **Path**: `C:\Users\THANUSH REDDY\Downloads\TCS_HACKATHON\production-disruption-early-warning\data\raw\microsoft_pdm\PdM_maint.csv`
- **Rows**: 3,286 | **Columns**: 3
- **Encoding**: `utf-8` | **Delimiter**: `','` | **Duplicate rows**: 0
- **Missing cells**: 0 | **Invalid timestamps**: 0 | **IQR outliers**: 0

| Column | Dtype | Missing | Unique | Min | Max | Outliers |
|---|---|---:|---:|---|---|---:|
| `datetime` | `str` | 0 (0.0%) | 374 | 2014-06-01T06:00:00 | 2016-01-01T06:00:00 | 0 |
| `machineID` | `int64` | 0 (0.0%) | 100 | 1.0 | 100.0 | 0 |
| `comp` | `str` | 0 (0.0%) | 4 | None | None | 0 |

### `PdM_telemetry.csv`
- **Path**: `C:\Users\THANUSH REDDY\Downloads\TCS_HACKATHON\production-disruption-early-warning\data\raw\microsoft_pdm\PdM_telemetry.csv`
- **Rows**: 876,100 | **Columns**: 6
- **Encoding**: `utf-8` | **Delimiter**: `','` | **Duplicate rows**: 0
- **Missing cells**: 0 | **Invalid timestamps**: 0 | **IQR outliers**: 42,732

| Column | Dtype | Missing | Unique | Min | Max | Outliers |
|---|---|---:|---:|---|---|---:|
| `datetime` | `str` | 0 (0.0%) | 8761 | 2015-01-01T06:00:00 | 2016-01-01T06:00:00 | 0 |
| `machineID` | `int64` | 0 (0.0%) | 100 | 1.0 | 100.0 | 0 |
| `volt` | `float64` | 0 (0.0%) | 876100 | 97.333603782359 | 255.124717259791 | 7466 |
| `rotate` | `float64` | 0 (0.0%) | 876100 | 138.432075304341 | 695.020984403396 | 8568 |
| `pressure` | `float64` | 0 (0.0%) | 876100 | 51.2371057734253 | 185.951997730866 | 15587 |
| `vibration` | `float64` | 0 (0.0%) | 876100 | 14.877053998383 | 76.7910723016723 | 11111 |

## Dataset: `ai4i` (1 CSV file(s))

### `ai4i2020.csv`
- **Path**: `C:\Users\THANUSH REDDY\Downloads\TCS_HACKATHON\production-disruption-early-warning\data\raw\ai4i\ai4i2020.csv`
- **Rows**: 10,000 | **Columns**: 14
- **Encoding**: `utf-8` | **Delimiter**: `','` | **Duplicate rows**: 0
- **Missing cells**: 0 | **Invalid timestamps**: 0 | **IQR outliers**: 487

| Column | Dtype | Missing | Unique | Min | Max | Outliers |
|---|---|---:|---:|---|---|---:|
| `UDI` | `int64` | 0 (0.0%) | 10000 | 1.0 | 10000.0 | 0 |
| `Product ID` | `str` | 0 (0.0%) | 10000 | None | None | 0 |
| `Type` | `str` | 0 (0.0%) | 3 | None | None | 0 |
| `Air temperature [K]` | `float64` | 0 (0.0%) | 93 | 295.3 | 304.5 | 0 |
| `Process temperature [K]` | `float64` | 0 (0.0%) | 82 | 305.7 | 313.8 | 0 |
| `Rotational speed [rpm]` | `int64` | 0 (0.0%) | 941 | 1168.0 | 2886.0 | 418 |
| `Torque [Nm]` | `float64` | 0 (0.0%) | 577 | 3.8 | 76.6 | 69 |
| `Tool wear [min]` | `int64` | 0 (0.0%) | 246 | 0.0 | 253.0 | 0 |
| `Machine failure` | `int64` | 0 (0.0%) | 2 | 0.0 | 1.0 | 0 |
| `TWF` | `int64` | 0 (0.0%) | 2 | 0.0 | 1.0 | 0 |
| `HDF` | `int64` | 0 (0.0%) | 2 | 0.0 | 1.0 | 0 |
| `PWF` | `int64` | 0 (0.0%) | 2 | 0.0 | 1.0 | 0 |
| `OSF` | `int64` | 0 (0.0%) | 2 | 0.0 | 1.0 | 0 |
| `RNF` | `int64` | 0 (0.0%) | 2 | 0.0 | 1.0 | 0 |
