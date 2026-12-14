# System Architecture – AI-Enabled Production Disruption Early Warning System

## 1. Multi-Layer Data Architecture
1. **Layer 1 (`data/raw/`)**: Unmodified original archives and CSVs from:
   - **MFG-005** (`xpertsystems/mfg005-sample`): 5 CSVs including 3,000 shift-line performance rows (118 columns).
   - **Microsoft PdM** (`ashishpatel26/...`): 5 CSVs including 876,100 hourly telemetry rows across 100 machines, 3,919 errors, 761 failures, and 3,286 maintenance events.
   - **UCI AI4I 2020** (`archive.ics.uci.edu/dataset/601`): 10,000 machine unit records across 5 failure modes (`TWF`, `HDF`, `PWF`, `OSF`, `RNF`).
2. **Layer 2 (`data/processed/`)**: Cleaned tables with preserved missingness indicators (`coolant_consumption_missing`), IQR outlier indicators, chronological sorting, and schema validation.
3. **Layer 3 (`data/standardized/`)**: Canonical field names mapped per source with `source_dataset`, `source_record_id`, `data_quality_status`, `is_synthetic`, and `feature_availability`.
4. **Layer 4 (`data/final/`)**: Unified analytics dataset (889,352 records across 31 canonical columns) and domain fact tables (`machine`, `production`, `quality`, `maintenance`, `inventory`) strictly preserving entity namespaces (`MS_M*`, `AI4I_U*`, `MFG_LINE_*`, `SIM_M*`) without fabricating cross-factory joins.
5. **Synthetic Operational Layer (`data/synthetic/`)**: Seed-42 reproducible tables (`material_inventory`, `workforce_schedule`, `production_orders`, `plant_operations`, `supplier_records`, `disruption_scenarios`), every row explicitly marked `is_synthetic=True`.

## 2. Machine Learning & Intelligence Layer
- **Model 1A (Microsoft PdM 24h Failure Early Warning)**: Causal rolling telemetry + error counts + time-since-maintenance features. Chronological split (`< 2015-10-01` train, `>= 2015-10-02` test with 24h buffer). Best model: `RandomForest` (F1 `0.9769`, ROC-AUC `0.9999`, Event Recall `1.0`, Mean Lead Time `23.41h`).
- **Model 1B (AI4I Benchmark)**: Stratified 80/20 split with thermodynamic/mechanical interaction features. Best model: `XGBoost` (F1 `0.8421`, ROC-AUC `0.9853`).
- **Model 2 (Production Disruption Risk)**: Chronological MFG-005 split (`< 2024` train, `>= 2024` test) using lagged line KPIs. Best model: `RandomForest` (F1 `0.8719`, ROC-AUC `0.7823`).
- **Model 3 (Quality Deviation Prediction)**: Chronological MFG-005 split. Best model: `XGBoost` (F1 `0.1912`, ROC-AUC `0.6464`; `RandomForest` ROC-AUC `0.6686`).
- **Model 4 (Unsupervised Anomaly Detection)**: `IsolationForest` fit on normal training telemetry (`ROC-AUC 0.7518` against future 24h failures).
- **Intelligence Engine (`src/intelligence/`)**: Configurable 0–100 Operational Risk Scoring, SHAP + threshold rule Root Cause Analysis, transparent Business Impact Estimation, and deterministic Action Recommendations.

## 3. Application Stack
- **Backend**: FastAPI + SQLAlchemy (SQLite local / MySQL via `DATABASE_URL`) serving real model predictions, SQLite-persisted alerts, SHAP XAI, and live What-If & Scenario Replay APIs.
- **Frontend**: React 18 + Vite + Tailwind CSS + Recharts + Lucide Icons across 8 operational views.
