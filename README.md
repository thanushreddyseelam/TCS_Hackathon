# SentinelFlow AI — Predictive Multi-Signal Manufacturing Decision Support System

> **TCS University Hackathon MVP** — Moving beyond passive monitoring dashboards to **predictive, business-impact-prioritized decision support** with cross-signal correlation, explicit preprocessing, hybrid AI reasoning, and role-based escalation.

## Why This Wins
- **Multi-Signal Correlation (5 Data Tables):** Combines machine telemetry, material inventory, shift schedules, quality defect logs, and unstructured operator/maintenance text notes.
- **Explicit Data Preprocessing (`src/preprocessing.py`):** Normalizes heterogeneous timestamps (`DD/MM/YYYY AM/PM`, UTC `Z`, Unix epoch → ISO-8601 IST), standardizes messy downtime codes (`mech_fail`, `M-Fail`, `sup_delay`, `VoltDrop`, `ScrapSpike`), imputes missing sensor pings, clips outlier spikes (`999.0`), and exposes a live **Data Pipeline & ML Accuracy** audit modal.
- **Business-Impact Prioritization (`src/impact_engine.py`):** Ranks alerts by `Disruption Probability × (4h Output Value + SLA Delay Penalty + Scrap Risk)` rather than raw failure probability alone — e.g., **Packaging Line B** (67.1% Material Shortage risk, ₹14.86L exposure) ranks #1 ahead of **CNC Line C** (83.9% Mechanical risk, ₹11.37L exposure) due to export SLA penalties.
- **3 Role-Tailored Views + Live Escalation:** Switch cleanly between **Plant Manager**, **Shift Supervisor**, and **Maintenance Team**; clicking the primary action logs a ticket, transitions status `Critical → Mitigating`, and increments *Downtime Avoided* & *Cost Saved*.
- **Offline-Safe Hybrid Reasoning & Live Disruption Injection:** Works 100% offline with zero external CDN or API dependencies (with optional `GEMINI_API_KEY` live LLM enhancement).

## Verified Model Accuracy (Held-Out 20% Stratified Test Split, n = 482)
| Metric | Multi-Signal Random Forest | Single-Sensor Baseline |
|---|---:|---:|
| **Disruption Accuracy** | **92.12%** | 84.65% (+7.47% gain) |
| **F1-Score** | **89.44%** | 77.30% |
| **ROC-AUC** | **0.9701** | — |
| **Recall** | **93.60%** | — |
| **Cause Classification Accuracy** | **91.91%** | — |
| **Time-to-Disruption MAE** | **0.98 hrs** | — |

## Quickstart
```bash
pip install -r requirements.txt
python app.py
```
Open `http://127.0.0.1:8000` in your browser.

To run the automated test suite:
```bash
python -m pytest -v
```

## 3-Minute Demo Flow
1. **0:00–0:30 (Problem Framing):** Passive dashboards show *what broke*; SentinelFlow predicts *what fails next, why, and what it costs*.
2. **0:30–1:30 (Impact Priority + Role Views):** Point out why Packaging Line B ranks #1 over CNC Line C by ₹ exposure; toggle **Plant Manager → Shift Supervisor → Maintenance Team**; open **Data Pipeline & ML Accuracy** to show timestamp/downtime cleaning and 92.12% accuracy.
3. **1:30–2:30 (Live Disruption + Escalation):** Select a scenario and click **Inject Live Disruption**, watch live preprocessing + ML re-rank the queue, then click the role action button to log a ticket and watch *Downtime Avoided* & *Cost Saved* climb.
4. **2:30–3:00 (ROI & Scalability):** Highlight modular FastAPI backend, zero-downtime fallback, and immediate plant rollout.
