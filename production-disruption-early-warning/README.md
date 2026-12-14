# AI-Enabled Production Disruption Early Warning System

An end-to-end manufacturing intelligence platform that detects early warning signs of machine failures and operational disruptions, explains probable root causes via SHAP & operational rules, quantifies estimated business impact, and recommends preventive interventions.

## Key Capabilities
1. **Multi-Source Data Acquisition & 4-Layer Integration**: Automated ingestion, quality profiling, independent preprocessing, canonical standardization, and unified analytics tables for **MFG-005** (HuggingFace), **Microsoft PdM** (GitHub), and **UCI AI4I 2020** (UCI ML Repository), plus an explicitly labelled synthetic operational layer (`seed=42`).
2. **Leak-Free Machine Learning Pipeline**:
   - **24h Machine Failure Early Warning** (`RandomForest`, ROC-AUC `0.9999`, F1 `0.9769`, Mean Lead Time `23.41h` on chronological test split).
   - **AI4I Failure Mode Benchmark** (`XGBoost`, ROC-AUC `0.9853`, F1 `0.8421`).
   - **Production Disruption Risk** (`RandomForest`, F1 `0.8719`, ROC-AUC `0.7823` on 2024 out-of-time test).
   - **Quality Deviation Prediction** (`XGBoost` / `RandomForest`).
   - **Unsupervised Telemetry Anomaly Detection** (`IsolationForest`, ROC-AUC `0.7518`).
3. **Explainable Risk, Business Impact & Recommendations**: Configurable 0–100 risk scoring (separate from ML probability and business impact), SHAP attribution, transparent financial loss formulas, and deterministic team playbooks.
4. **FastAPI Backend + 8-Page React Dashboard**: Executive Overview, Machine Intelligence, Early Warning Center, Root Cause & XAI, Production Intelligence, Material & Workforce, AI Recommendations, and interactive What-If & 5-Scenario Demo Replay.

## Project Structure
```text
production-disruption-early-warning/
├── data/               # raw/, processed/, standardized/, synthetic/, final/, reports/
├── notebooks/          # 01_dataset_inspection.ipynb .. 07_model_evaluation.ipynb
├── src/
│   ├── data/           # download.py, inspect.py, preprocess.py, generate_synthetic.py, integrate.py, validate.py
│   ├── features/       # feature_engineering.py
│   ├── models/         # machine_failure.py, disruption_prediction.py, quality_prediction.py, anomaly_detection.py, train_all.py
│   └── intelligence/   # risk_scoring.py, root_cause.py, business_impact.py, recommendations.py
├── models/             # Serialized .joblib artifacts, model_comparison.csv, evaluation_report.md
├── backend/            # FastAPI app, SQLAlchemy models, services, routes, schemas
├── frontend/           # React + Tailwind + Recharts + Lucide dashboard
├── tests/              # Pytest suite (data, ML, intelligence, API integration)
├── scripts/            # run_pipeline.py, generate_notebooks.py, start_dev.ps1
└── docs/               # architecture.md
```

## Setup & Execution

### 1. Python Environment & Data/ML Pipeline
```powershell
cd production-disruption-early-warning
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m scripts.run_pipeline
```

### 2. Run Automated Tests
```powershell
.\.venv\Scripts\python.exe -m pytest -v
```

### 3. Start Backend & Frontend
Terminal 1 (FastAPI on port 8000):
```powershell
.\.venv\Scripts\python.exe -m uvicorn backend.main:app --host 127.0.0.1 --port 8000
```
Terminal 2 (React Vite on port 5173):
```powershell
cd frontend
npm install
npm run dev
```
Open `http://localhost:5173` in your browser (API docs at `http://127.0.0.1:8000/docs`).
