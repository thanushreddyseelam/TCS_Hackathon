# SentinelFlow — Predictive Manufacturing Decision Support System

> **TCS University Hackathon MVP** — Trained on 3 real public manufacturing datasets with an Apple-inspired Operations Intelligence UI.

## Real Datasets Used for Training & Evaluation
1. **Microsoft Azure Predictive Maintenance (`PdM_*.csv`):** `876,100` hourly telemetry readings + `3,919` error logs + `3,286` maintenance records + `761` component failures across `100` machines → `5,984` rolling 24h windows (`data/processed/microsoft_pdm_windows.csv`).
   - **Accuracy:** `98.83%` | **F1-Score:** `98.60%` | **ROC-AUC:** `0.9995` | **Component Cause Acc:** `98.92%`
   - **+30.77% gain** over a single-sensor vibration threshold baseline (`68.06%`).
2. **UCI AI4I 2020 Predictive Maintenance (`ai4i2020.csv`):** `10,000` physical process records (`Air/Process Temp`, `RPM`, `Torque`, `Tool Wear` + engineered `ΔT`, `Power`, `Wear×Torque`).
   - **Accuracy:** `98.25%` | **F1-Score:** `74.45%` | **ROC-AUC:** `0.9791` | **Failure Mode Acc:** `98.30%`
3. **HuggingFace `xpertsystems/mfg005-sample` (`mfg005_synthetic_line_performance.csv`):** `3,000` shift-line OEE, bottleneck utilization, defect PPM, and workforce records.
   - **Accuracy:** `88.69%` | **F1-Score:** `84.55%` | **ROC-AUC:** `0.9453`

## Key Capabilities
- **Explicit Data Preprocessing (`src/preprocessing.py`):** Normalizes inconsistent timestamps (`DD/MM/YYYY AM/PM`, UTC `Z`, Unix epoch → ISO-8601 `+05:30`), standardizes downtime codes (`mech_fail`, `sup_delay`, `VoltDrop`, `ScrapSpike`), imputes missing pings, clips sensor spikes, and scores operator floor notes.
- **Business-Impact Prioritization (`src/impact_engine.py`):** Ranks production lines by `Disruption Probability × (Lost Output + SLA Delay Penalty + Scrap Cost)`.
- **Clean Apple-Inspired UI (`static/index.html`):** Light-mode SF Pro typography, frosted top bar, segmented role switcher (**Plant Manager**, **Shift Supervisor**, **Maintenance Team**), 3-dataset agreement bars, plain-English explanations, inline SVG telemetry charts, **Simulate Issue**, **Models & Datasets** modal, and **Action History** audit log.

## Quickstart
```bash
pip install -r requirements.txt
python app.py
```
Open `http://127.0.0.1:8000` in your browser.

Run automated tests:
```bash
python -m pytest -v
```
