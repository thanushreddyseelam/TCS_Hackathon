# Machine Learning Model Evaluation Report

## 1. Evaluation Methodology & Leakage Prevention
- **Microsoft PdM (24h Early Warning)**: Strict chronological split (`train < 2015-10-01`, `test >= 2015-10-02` with 24h purge gap). All rolling telemetry and maintenance features are strictly causal.
- **UCI AI4I 2020 (Benchmark)**: Stratified 80/20 split (`random_state=42`) on static unit records.
- **MFG-005 Production Disruption & Quality Deviation**: Chronological split (`train < 2024-01-01`, `test >= 2024-01-01`) using lagged historical line KPIs and pre-shift capacity/staffing parameters.
- **Anomaly Detection**: Unsupervised Isolation Forest and 3-sigma statistical detector fit strictly on normal (`failure_next_24h == 0`) training telemetry.

## 2. Selected Best Models
- **machine_failure_microsoft_24h**: `RandomForest`
- **machine_failure_ai4i_benchmark**: `XGBoost`
- **production_disruption_risk**: `RandomForest`
- **quality_deviation_prediction**: `XGBoost`
- **anomaly_detection_telemetry**: `IsolationForest`

## 3. Model Comparison Table

| Task | Algorithm | Split | Accuracy | Precision | Recall | F1 | ROC-AUC | False Alarm Rate | Event Recall | Mean Lead Time (h) |
|---|---|---|---:|---:|---:|---:|---:|---:|---:|---:|
| `machine_failure_microsoft_24h` | `LogisticRegression` | `chronological_train_lt_2015_10_01_test_ge_2015_10_02` | 0.9761 | 0.4293 | 0.9995 | 0.6007 | 0.9976 | 0.0243 | 1.0 | 23.46 |
| `machine_failure_microsoft_24h` | `RandomForest` | `chronological_train_lt_2015_10_01_test_ge_2015_10_02` | 0.9992 | 0.9585 | 0.9959 | 0.9769 | 0.9999 | 0.0008 | 1.0 | 23.41 |
| `machine_failure_microsoft_24h` | `XGBoost` | `chronological_train_lt_2015_10_01_test_ge_2015_10_02` | 0.9991 | 0.9537 | 0.9985 | 0.9756 | 0.9999 | 0.0009 | 1.0 | 23.45 |
| `machine_failure_ai4i_benchmark` | `LogisticRegression` | `stratified_80_20_static` | 0.858 | 0.1786 | 0.8824 | 0.297 | 0.9395 | 0.1429 | 0.8824 | 0.0 |
| `machine_failure_ai4i_benchmark` | `RandomForest` | `stratified_80_20_static` | 0.99 | 0.9615 | 0.7353 | 0.8333 | 0.9731 | 0.001 | 0.7353 | 0.0 |
| `machine_failure_ai4i_benchmark` | `XGBoost` | `stratified_80_20_static` | 0.9895 | 0.8615 | 0.8235 | 0.8421 | 0.9853 | 0.0047 | 0.8235 | 0.0 |
| `production_disruption_risk` | `RandomForest` | `chronological_train_lt_2024_test_ge_2024` | 0.7902 | 0.8591 | 0.8851 | 0.8719 | 0.7823 | 0.605 | 0.8851 | 8.0 |
| `production_disruption_risk` | `XGBoost` | `chronological_train_lt_2024_test_ge_2024` | 0.7366 | 0.8939 | 0.7641 | 0.8239 | 0.7866 | 0.3782 | 0.7641 | 8.0 |
| `quality_deviation_prediction` | `RandomForest` | `chronological_train_lt_2024_test_ge_2024` | 0.8943 | 0.24 | 0.1154 | 0.1558 | 0.6686 | 0.0337 | 0.1154 | 8.0 |
| `quality_deviation_prediction` | `XGBoost` | `chronological_train_lt_2024_test_ge_2024` | 0.8211 | 0.1548 | 0.25 | 0.1912 | 0.6464 | 0.1261 | 0.25 | 8.0 |
| `anomaly_detection_telemetry` | `IsolationForest` | `chronological_unsupervised_normal_train` | 0.9582 | 0.0547 | 0.0812 | 0.0653 | 0.7518 | 0.0257 | 0.0812 | 0.0 |
| `anomaly_detection_telemetry` | `StatisticalZScore_3Sigma` | `chronological_unsupervised_normal_train` | 0.9584 | 0.0808 | 0.1266 | 0.0987 | 0.7166 | 0.0264 | 0.1266 | 0.0 |

## 4. Top Feature Importances by Task

### `machine_failure_ai4i_benchmark` (`XGBoost`)
| Feature | Relative Importance |
|---|---:|
| `torque_speed_ratio` | 0.2484 |
| `power_w` | 0.1978 |
| `tool_wear_min` | 0.1391 |
| `rotational_speed_rpm` | 0.1329 |
| `overstrain_index` | 0.0735 |
| `temp_diff_k` | 0.0717 |
| `torque_nm` | 0.0691 |
| `air_temperature_k` | 0.0293 |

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

### `production_disruption_risk` (`RandomForest`)
| Feature | Relative Importance |
|---|---:|
| `operator_skill_code` | 0.2156 |
| `downtime_unplanned_minutes_roll3` | 0.0618 |
| `equipment_condition_score` | 0.0599 |
| `demand_load_ratio` | 0.0546 |
| `downtime_unplanned_minutes_lag1` | 0.0511 |
| `equipment_age_years` | 0.0496 |
| `oee_overall_roll3` | 0.0392 |
| `bottleneck_utilisation_pct_roll3` | 0.0378 |

### `quality_deviation_prediction` (`XGBoost`)
| Feature | Relative Importance |
|---|---:|
| `demand_load_ratio` | 0.0937 |
| `cpk_primary_characteristic_roll3` | 0.0722 |
| `operator_skill_code` | 0.0592 |
| `defect_rate_ppm_lag1` | 0.0586 |
| `absenteeism_rate_pct` | 0.0562 |
| `equipment_age_years` | 0.0553 |
| `number_of_stations` | 0.0551 |
| `defect_rate_ppm_roll3` | 0.0535 |
