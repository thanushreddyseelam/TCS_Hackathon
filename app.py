"""SentinelFlow AI — FastAPI Decision Support Server."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any
import uuid

from fastapi import FastAPI, HTTPException
from fastapi.responses import HTMLResponse
from pydantic import BaseModel
import pandas as pd

from src.data_generator import (
    LIVE_DISRUPTION_PRESETS,
    generate_historical_dataset,
    generate_live_plant_tables,
)
from src.impact_engine import compute_plant_kpis, score_business_impact
from src.ml_engine import MultiSignalRiskEngine
from src.preprocessing import preprocess_plant_tables
from src.reasoning_engine import ROLE_PRIMARY_ACTIONS, generate_line_reasoning


IST_TZ = timezone(timedelta(hours=5, minutes=30))
BASE_DIR = Path(__file__).resolve().parent


class EscalateRequest(BaseModel):
    line_id: str
    role: str
    custom_note: str = ""


class InjectDisruptionRequest(BaseModel):
    preset_id: str = "supplier_film_crisis"


class PlantDecisionStore:
    """In-memory state manager coordinating preprocessing, ML inference, impact, and escalations."""

    def __init__(self) -> None:
        self.ml_engine = MultiSignalRiskEngine()
        hist_df = generate_historical_dataset(n_samples=2400, seed=123)
        self.model_metrics = self.ml_engine.train_and_evaluate(hist_df)
        self.reset()

    def reset(self) -> None:
        self.raw_tables = generate_live_plant_tables()
        self.mitigation_state: dict[str, str] = {}
        self.escalations: list[dict[str, Any]] = []
        self.injected_events: list[str] = []
        self._recompute()

    def _recompute(self) -> None:
        cleaned_tables, features_df, audit = preprocess_plant_tables(self.raw_tables)
        self.cleaned_tables = cleaned_tables
        self.audit = audit
        predictions = self.ml_engine.predict_lines(features_df)
        pred_by_line = {p["line_id"]: p for p in predictions}

        # Rank by raw ML probability first so we can show Impact Priority Rank vs ML Risk Rank
        prob_sorted = sorted(predictions, key=lambda x: x["disruption_probability"], reverse=True)
        prob_rank_map = {p["line_id"]: idx + 1 for idx, p in enumerate(prob_sorted)}

        enriched: list[dict[str, Any]] = []
        for _, row in features_df.iterrows():
            row_dict = row.to_dict()
            line_id = str(row_dict["line_id"])
            pred = pred_by_line[line_id]
            status = self.mitigation_state.get(line_id, "Active")
            impact = score_business_impact(row_dict, pred, mitigation_status=status)
            reasoning = generate_line_reasoning(row_dict, pred, impact, use_live_llm=False)

            enriched.append(
                {
                    "line_id": line_id,
                    "ml_risk_rank": prob_rank_map[line_id],
                    "signals": row_dict,
                    "prediction": pred,
                    "impact": impact,
                    "reasoning": reasoning,
                }
            )

        # Primary sort: Business Impact Priority Score (INR at Risk) descending
        enriched.sort(key=lambda item: item["impact"]["priority_score_inr"], reverse=True)
        for idx, item in enumerate(enriched):
            item["impact_priority_rank"] = idx + 1

        self.enriched_lines = enriched
        self.kpis = compute_plant_kpis(enriched, self.escalations)

    def escalate(self, line_id: str, role: str, custom_note: str = "") -> dict[str, Any]:
        if role not in ROLE_PRIMARY_ACTIONS:
            raise HTTPException(status_code=400, detail=f"Invalid role '{role}'.")
        target = next((item for item in self.enriched_lines if item["line_id"] == line_id), None)
        if target is None:
            raise HTTPException(status_code=404, detail=f"Unknown line_id '{line_id}'.")

        self.mitigation_state[line_id] = "Mitigating"
        action_meta = ROLE_PRIMARY_ACTIONS[role]
        now_str = datetime.now(IST_TZ).strftime("%H:%M:%S IST")

        ticket = {
            "ticket_id": f"ESC-{uuid.uuid4().hex[:6].upper()}",
            "timestamp": now_str,
            "line_id": line_id,
            "line_name": target["impact"]["line_name"],
            "role": action_meta["label"],
            "action_taken": action_meta["button_text"],
            "ticket_type": action_meta["ticket_type"],
            "predicted_cause": target["prediction"]["predicted_cause"],
            "downtime_avoided_h": target["impact"]["potential_downtime_saved_h"],
            "cost_saved_inr": target["impact"]["potential_savings_inr"],
            "note": custom_note.strip() or target["reasoning"]["role_views"][role]["recommended_actions"][0],
        }
        self.escalations.insert(0, ticket)
        self._recompute()
        return {"ticket": ticket, "dashboard": self.get_dashboard()}

    def inject_disruption(self, preset_id: str) -> dict[str, Any]:
        if preset_id not in LIVE_DISRUPTION_PRESETS:
            raise HTTPException(status_code=404, detail=f"Unknown preset '{preset_id}'.")

        preset = LIVE_DISRUPTION_PRESETS[preset_id]
        line_id = preset["line_id"]
        now_ist = datetime.now(IST_TZ)
        # Deliberately emit a messy timestamp to verify live preprocessing
        messy_ts = now_ist.strftime("%d/%m/%Y %I:%M %p")

        # Grab latest clean telemetry row for this line and apply sudden live delta
        latest_clean = self.cleaned_tables["machine_telemetry"]
        latest_line_t = latest_clean[latest_clean["line_id"] == line_id].iloc[-1]
        latest_line_q = self.cleaned_tables["quality_defect_logs"]
        latest_line_q = latest_line_q[latest_line_q["line_id"] == line_id].iloc[-1]

        new_t = {
            "timestamp": messy_ts,
            "line_id": line_id,
            "temp_c": round(float(latest_line_t["temp_c"]) + preset["temp_delta"], 2),
            "vibration_mms": round(float(latest_line_t["vibration_mms"]) + preset["vibration_delta"], 2),
            "motor_current_a": round(float(latest_line_t["motor_current_a"]) + preset["amp_delta"], 2),
            "cycle_time_s": round(float(latest_line_t["cycle_time_s"]) + preset["cycle_delta"], 2),
            "coolant_pressure_bar": round(max(1.8, float(latest_line_t["coolant_pressure_bar"]) + preset["pressure_delta"]), 2),
        }
        self.raw_tables["machine_telemetry"] = pd.concat(
            [self.raw_tables["machine_telemetry"], pd.DataFrame([new_t])], ignore_index=True
        )

        # Update inventory & shift snapshot
        inv_mask = self.raw_tables["material_inventory"]["line_id"] == line_id
        self.raw_tables["material_inventory"].loc[inv_mask, "spare_part_stock"] = preset["spare_part_stock"]
        self.raw_tables["material_inventory"].loc[inv_mask, "raw_buffer_hours"] = preset["raw_buffer_hours"]
        self.raw_tables["material_inventory"].loc[inv_mask, "supplier_delay_hours"] = preset["supplier_delay_hours"]
        self.raw_tables["material_inventory"].loc[inv_mask, "timestamp"] = now_ist.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")

        sh_mask = self.raw_tables["shift_schedules"]["line_id"] == line_id
        self.raw_tables["shift_schedules"].loc[sh_mask, "assigned_crew"] = preset["assigned_crew"]
        self.raw_tables["shift_schedules"].loc[sh_mask, "operator_fatigue_idx"] = preset["operator_fatigue_idx"]

        new_q = {
            "timestamp": now_ist.strftime("%b %d %Y %H:%M"),
            "line_id": line_id,
            "scrap_rate_pct": round(float(latest_line_q["scrap_rate_pct"]) + preset["scrap_delta"], 2),
            "dimensional_variance_mm": round(float(latest_line_q["dimensional_variance_mm"]) + preset["dim_var_delta"], 3),
            "raw_downtime_code": preset["raw_downtime_code"],
        }
        self.raw_tables["quality_defect_logs"] = pd.concat(
            [self.raw_tables["quality_defect_logs"], pd.DataFrame([new_q])], ignore_index=True
        )

        new_note = {
            "timestamp": str(int(now_ist.timestamp())),
            "line_id": line_id,
            "author_role": preset["note_role"],
            "note_text": preset["note_text"],
        }
        self.raw_tables["operator_notes"] = pd.concat(
            [self.raw_tables["operator_notes"], pd.DataFrame([new_note])], ignore_index=True
        )

        # Reset mitigation state for the impacted line so judges see new alert turn Critical
        self.mitigation_state[line_id] = "Active"
        self.injected_events.append(preset["label"])
        self._recompute()
        return {"injected": preset["label"], "dashboard": self.get_dashboard()}

    def get_dashboard(self) -> dict[str, Any]:
        return {
            "kpis": self.kpis,
            "lines": self.enriched_lines,
            "model_metrics": self.model_metrics,
            "preprocessing_audit": self.audit.to_dict(),
            "escalations": self.escalations,
            "role_actions": ROLE_PRIMARY_ACTIONS,
            "disruption_presets": [
                {"id": k, "label": v["label"], "line_id": v["line_id"]}
                for k, v in LIVE_DISRUPTION_PRESETS.items()
            ],
            "injected_events": self.injected_events,
        }


app = FastAPI(title="SentinelFlow AI — Predictive Manufacturing DSS", version="1.0.0")
store = PlantDecisionStore()


@app.get("/", response_class=HTMLResponse)
def serve_ui() -> HTMLResponse:
    html_path = BASE_DIR / "static" / "index.html"
    return HTMLResponse(content=html_path.read_text(encoding="utf-8"))


@app.get("/api/dashboard")
def get_dashboard() -> dict[str, Any]:
    return store.get_dashboard()


@app.post("/api/escalate")
def post_escalate(req: EscalateRequest) -> dict[str, Any]:
    return store.escalate(line_id=req.line_id, role=req.role, custom_note=req.custom_note)


@app.post("/api/inject-disruption")
def post_inject_disruption(req: InjectDisruptionRequest) -> dict[str, Any]:
    return store.inject_disruption(preset_id=req.preset_id)


@app.post("/api/reset")
def post_reset() -> dict[str, Any]:
    store.reset()
    return {"status": "reset", "dashboard": store.get_dashboard()}


@app.get("/api/pipeline-health")
def get_pipeline_health() -> dict[str, Any]:
    return {
        "preprocessing_audit": store.audit.to_dict(),
        "model_metrics": store.model_metrics,
    }


if __name__ == "__main__":
    import uvicorn

    uvicorn.run("app:app", host="127.0.0.1", port=8000, reload=False)
