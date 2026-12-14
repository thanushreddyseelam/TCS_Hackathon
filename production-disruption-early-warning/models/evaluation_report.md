# Machine Learning Model Evaluation Report

## 1. Evaluation Methodology & Leakage Prevention
- **Microsoft PdM (24h Early Warning)**: Strict chronological split (`train < 2015-10-01`, `test >= 2015-10-02` with 24h purge gap). All rolling telemetry and maintenance features are strictly causal.
- **UCI AI4I 2020 (Benchmark)**: Stratified 80/20 split (`random_state=42`) on static unit records.
- **MFG-005 Production Disruption & Quality Deviation**: Chronological split (`train < 2024-01-01`, `test >= 2024-01-01`) using lagged historical line KPIs and pre-shift capacity/staffing parameters.
- **Anomaly Detection**: Unsupervised Isolation Forest and 3-sigma statistical detector fit strictly on normal (`failure_next_24h == 0`) training telemetry.

## 2. Selected Best Models
- **machine_failure_microsoft_24h**: `RandomForest`
- **machine_failure_ai4i_benchmark**: `XGBoost`
- **production_disruption_risk**: `GradientBoosting`
- **quality_deviation_prediction**: `GradientBoosting`
- **anomaly_detection_telemetry**: `IsolationForest`

## 3. Model Comparison Table

| Task | Algorithm | Split | Accuracy | Precision | Recall | F1 | ROC-AUC | False Alarm Rate | Event Recall | Mean Lead Time (h) |
|---|---|---|---:|---:|---:|---:|---:|---:|---:|---:|
| `machine_failure_microsoft_24h` | `LogisticRegression` | `chronological_train_lt_2015_10_01_test_ge_2015_10_02` | 0.9761 | 0.4293 | 0.9995 | 0.6007 | 0.9976 | 0.0243 | 1.0 | 23.46 |
| `machine_failure_microsoft_24h` | `RandomForest` | `chronological_train_lt_2015_10_01_test_ge_2015_10_02` | 0.9992 | 0.9585 | 0.9959 | 0.9769 | 0.9999 | 0.0008 | 1.0 | 23.41 |
| `machine_failure_microsoft_24h` | `XGBoost` | `chronological_train_lt_2015_10_01_test_ge_2015_10_02` | 0.9991 | 0.9537 | 0.9985 | 0.9756 | 0.9999 | 0.0009 | 1.0 | 23.45 |
| `machine_failure_ai4i_benchmark` | `LogisticRegression` | `stratified_80_20_static` | 0.871 | 0.1895 | 0.8529 | 0.3102 | 0.9442 | 0.1284 | 0.8529 | 0.0 |
| `machine_failure_ai4i_benchmark` | `RandomForest` | `stratified_80_20_static` | 0.9895 | 0.9608 | 0.7206 | 0.8235 | 0.9738 | 0.001 | 0.7206 | 0.0 |
| `machine_failure_ai4i_benchmark` | `XGBoost` | `stratified_80_20_static` | 0.991 | 0.9032 | 0.8235 | 0.8615 | 0.9798 | 0.0031 | 0.8235 | 0.0 |
| `production_disruption_risk` | `RandomForest` | `chronological_train_lt_2024_test_ge_2024` | 0.7886 | 0.8574 | 0.8851 | 0.871 | 0.7923 | 0.6134 | 0.8851 | 8.0 |
| `production_disruption_risk` | `XGBoost` | `chronological_train_lt_2024_test_ge_2024` | 0.7268 | 0.902 | 0.7419 | 0.8142 | 0.7858 | 0.3361 | 0.7419 | 8.0 |
| `production_disruption_risk` | `GradientBoosting` | `chronological_train_lt_2024_test_ge_2024` | 0.8276 | 0.8397 | 0.9718 | 0.9009 | 0.7885 | 0.7731 | 0.9718 | 8.0 |
| `quality_deviation_prediction` | `RandomForest` | `chronological_train_lt_2024_test_ge_2024_thr_0.42` | 0.8049 | 0.1383 | 0.25 | 0.1781 | 0.6898 | 0.1439 | 0.25 | 8.0 |
| `quality_deviation_prediction` | `XGBoost` | `chronological_train_lt_2024_test_ge_2024_thr_0.58` | 0.8407 | 0.1892 | 0.2692 | 0.2222 | 0.6831 | 0.1066 | 0.2692 | 8.0 |
| `quality_deviation_prediction` | `GradientBoosting` | `chronological_train_lt_2024_test_ge_2024_thr_0.2` | 0.8911 | 0.2973 | 0.2115 | 0.2472 | 0.7068 | 0.0462 | 0.2115 | 8.0 |
| `anomaly_detection_telemetry` | `IsolationForest` | `chronological_unsupervised_normal_train` | 0.9663 | 0.27 | 0.5137 | 0.3539 | 0.934 | 0.0255 | 0.5137 | 0.0 |
| `anomaly_detection_telemetry` | `StatisticalZScore_3Sigma` | `chronological_unsupervised_normal_train` | 0.889 | 0.1395 | 1.0 | 0.2448 | 0.9706 | 0.113 | 1.0 | 0.0 |

## 4. Top Feature Importances by Task

### `machine_failure_ai4i_benchmark` (`XGBoost`)
| Feature | Relative Importance |
|---|---:|
| `torque_speed_ratio` | 0.2602 |
| `power_w` | 0.1819 |
| `tool_wear_min` | 0.0997 |
| `rotational_speed_rpm` | 0.0940 |
| `wear_power_interaction` | 0.0803 |
| `overstrain_index` | 0.0653 |
| `torque_nm` | 0.0620 |
| `temp_diff_k` | 0.0599 |

### `machine_failure_microsoft_24h` (`RandomForest`)
| Feature | Relative Importance |
|---|---:|
| `error_count_24h` | 0.2990 |
| `hours_since_last_maint` | 0.2519 |
| `error_count_48h` | 0.1775 |
| `volt_mean_24h` | 0.0481 |
| `rotate_mean_24h` | 0.0374 |
| `vibration_mean_24h` | 0.0331 |
| `rotate_mean_6h` | 0.0328 |
| `pressure_mean_24h` | 0.0226 |

### `production_disruption_risk` (`GradientBoosting`)
| Feature | Relative Importance |
|---|---:|
| `operator_skill_code` | 0.2308 |
| `downtime_unplanned_minutes_exp_mean` | 0.0738 |
| `condition_age_ratio` | 0.0690 |
| `demand_load_ratio` | 0.0484 |
| `equipment_condition_score` | 0.0441 |
| `cross_training_ratio_pct` | 0.0388 |
| `mtbf_minutes_lag1` | 0.0368 |
| `planned_production_quantity` | 0.0294 |

### `quality_deviation_prediction` (`GradientBoosting`)
| Feature | Relative Importance |
|---|---:|
| `demand_load_ratio` | 0.3079 |
| `actual_cycle_time_avg_seconds_roll3` | 0.0658 |
| `cycle_degradation_ratio` | 0.0581 |
| `condition_age_ratio` | 0.0537 |
| `defect_rate_ppm_exp_mean` | 0.0504 |
| `oee_quality_roll3` | 0.0415 |
| `actual_cycle_time_avg_seconds_lag1` | 0.0412 |
| `energy_per_good_unit_kwh_lag1` | 0.0401 |
