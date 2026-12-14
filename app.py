"""SentinelFlow AI — FastAPI Decision Support Server (Real-Dataset Edition)."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any
import uuid

from fastapi import FastAPI, HTTPException
from fastapi.responses import HTMLResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel
import numpy as np
import pandas as pd

from src.data_generator import LIVE_DISRUPTION_PRESETS, generate_live_plant_tables
from src.dataset_analyzer import analyze_uploaded_csv, get_sample_csv_payload
from src.impact_engine import compute_plant_kpis, score_business_impact
from src.ml_engine import MultiDatasetRiskEngine
from src.preprocessing import preprocess_plant_tables
from src.real_data_pipeline import RAW_DIR, load_and_prepare_ai4i
from src.reasoning_engine import ROLE_PRIMARY_ACTIONS, generate_line_reasoning


IST_TZ = timezone(timedelta(hours=5, minutes=30))
BASE_DIR = Path(__file__).resolve().parent


class EscalateRequest(BaseModel):
    line_id: str
    role: str
    custom_note: str = ""


class InjectDisruptionRequest(BaseModel):
    preset_id: str = "supplier_film_crisis"


class WhatIfRequest(BaseModel):
    line_id: str
    process_temp_c: float
    vibration: float
    raw_buffer_hours: float
    supplier_delay_hours: float
    operator_note: str = ""


class DatasetUploadRequest(BaseModel):
    filename: str = "uploaded_dataset.csv"
    csv_text: str


class SampleDatasetRequest(BaseModel):
    sample_id: str = "messy_telemetry"


class ApplyDatasetRequest(BaseModel):
    rows: list[dict[str, Any]]


class PlantDecisionStore:
    """In-memory state manager coordinating preprocessing, 3-dataset ML inference, impact, and escalations."""

    def __init__(self) -> None:
        self.ml_engine = MultiDatasetRiskEngine()
        self.model_metrics = self.ml_engine.load_or_train(force_retrain=False)
        self.dataset_stats = self.ml_engine.dataset_stats
        pareto_df = pd.read_csv(RAW_DIR / "mfg005" / "downtime_pareto.csv")
        self.downtime_pareto = [
            {
                "category": str(r["category"]).replace("downtime_category_", "").replace("_", " ").title(),
                "total_minutes": round(float(r["total_minutes"]), 1),
                "cumulative_pct": round(float(r["cumulative_pct"]), 1),
            }
            for _, r in pareto_df.iterrows()
        ]
        ai4i_df, _ = load_and_prepare_ai4i()
        ai_ok = ai4i_df[ai4i_df["failure"] == 0].sample(n=85, random_state=42)
        ai_fail = ai4i_df[ai4i_df["failure"] == 1].sample(n=65, random_state=42)
        self.ai4i_scatter = {
            "healthy": [
                {"x": round(float(r["rpm"]), 1), "y": round(float(r["torque_nm"]), 2)}
                for _, r in ai_ok.iterrows()
            ],
            "failures": [
                {"x": round(float(r["rpm"]), 1), "y": round(float(r["torque_nm"]), 2)}
                for _, r in ai_fail.iterrows()
            ],
        }
        self.reset()

    def reset(self) -> None:
        self.sim_time = datetime(2026, 12, 14, 13, 15, 0, tzinfo=IST_TZ)
        self.sim_tick = 0
        self.prev_prob_by_line: dict[str, float] = {}
        self.raw_tables = generate_live_plant_tables(base_time=self.sim_time)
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

        prob_sorted = sorted(predictions, key=lambda x: x["disruption_probability"], reverse=True)
        prob_rank_map = {p["line_id"]: idx + 1 for idx, p in enumerate(prob_sorted)}

        enriched: list[dict[str, Any]] = []
        healthy_lines = sorted(
            [
                str(r["line_id"])
                for _, r in features_df.iterrows()
                if pred_by_line[str(r["line_id"])]["disruption_probability"] < 0.35
            ],
            key=lambda lid: pred_by_line[lid]["disruption_probability"],
        )
        for _, row in features_df.iterrows():
            row_dict = row.to_dict()
            line_id = str(row_dict["line_id"])
            pred = pred_by_line[line_id]
            status = self.mitigation_state.get(line_id, "Active")
            impact = score_business_impact(row_dict, pred, mitigation_status=status)
            fallback_candidates = [lid for lid in healthy_lines if lid != line_id]
            row_dict["backup_line_hint"] = (
                f"healthy {fallback_candidates[0].replace('_', ' ').title().replace('Line ', 'Line ')}"
                if fallback_candidates
                else "standby sub-assembly cell"
            )
            cur_prob = float(pred["disruption_probability_pct"])
            prev_prob = float(self.prev_prob_by_line.get(line_id, cur_prob))
            risk_delta = round(cur_prob - prev_prob, 1)
            row_dict["prev_prob_pct"] = prev_prob
            row_dict["risk_delta_pct"] = risk_delta
            row_dict["sim_tick"] = self.sim_tick
            pred["prev_prob_pct"] = prev_prob
            pred["risk_delta_pct"] = risk_delta

            reasoning = generate_line_reasoning(row_dict, pred, impact, use_live_llm=False)
            self.prev_prob_by_line[line_id] = cur_prob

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

        latest_clean = self.cleaned_tables["machine_telemetry"]
        latest_t = latest_clean[latest_clean["line_id"] == line_id].iloc[-1]
        latest_q = self.cleaned_tables["quality_defect_logs"]
        latest_q = latest_q[latest_q["line_id"] == line_id].iloc[-1]

        new_t = {
            "timestamp": now_ist.strftime("%d/%m/%Y %I:%M %p"),
            "line_id": line_id,
            "air_temp_c": round(float(latest_t["air_temp_c"]) + preset["air_temp_delta"], 2),
            "process_temp_c": round(float(latest_t["process_temp_c"]) + preset["process_temp_delta"], 2),
            "rpm": round(float(latest_t["rpm"]) + preset["rpm_delta"], 1),
            "torque_nm": round(float(latest_t["torque_nm"]) + preset["torque_delta"], 2),
            "tool_wear_min": preset["tool_wear_min"],
            "type_code": float(latest_t["type_code"]),
            "volt": round(float(latest_t["volt"]) + preset["volt_delta"], 2),
            "pressure": round(max(55.0, float(latest_t["pressure"]) + preset["pressure_delta"]), 2),
            "vibration": round(float(latest_t["vibration"]) + preset["vibration_delta"], 2),
            "cycle_time_s": round(float(latest_t["cycle_time_s"]) + preset["cycle_delta"], 2),
            "error1_24h": preset["errors"][0],
            "error2_24h": preset["errors"][1],
            "error3_24h": preset["errors"][2],
            "error4_24h": preset["errors"][3],
            "error5_24h": preset["errors"][4],
            "days_since_maint": preset["days_since_maint"],
            "machine_age": float(latest_t["machine_age"]),
            "model_code": float(latest_t["model_code"]),
        }
        self.raw_tables["machine_telemetry"] = pd.concat(
            [self.raw_tables["machine_telemetry"], pd.DataFrame([new_t])], ignore_index=True
        )

        inv_mask = self.raw_tables["material_inventory"]["line_id"] == line_id
        self.raw_tables["material_inventory"].loc[inv_mask, "spare_part_stock"] = preset["spare_part_stock"]
        self.raw_tables["material_inventory"].loc[inv_mask, "raw_buffer_hours"] = preset["raw_buffer_hours"]
        self.raw_tables["material_inventory"].loc[inv_mask, "supplier_delay_hours"] = preset["supplier_delay_hours"]
        self.raw_tables["material_inventory"].loc[inv_mask, "timestamp"] = now_ist.astimezone(timezone.utc).strftime(
            "%Y-%m-%dT%H:%M:%SZ"
        )

        sh_mask = self.raw_tables["shift_schedules"]["line_id"] == line_id
        self.raw_tables["shift_schedules"].loc[sh_mask, "assigned_crew"] = preset["assigned_crew"]
        self.raw_tables["shift_schedules"].loc[sh_mask, "oee_performance"] = preset["oee_performance"]

        new_q = {
            "timestamp": now_ist.strftime("%b %d %Y %H:%M"),
            "line_id": line_id,
            "scrap_rate_pct": round(float(latest_q["scrap_rate_pct"]) + preset["scrap_delta"], 2),
            "dimensional_variance_mm": round(float(latest_q["dimensional_variance_mm"]) + preset["dim_var_delta"], 3),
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

        self.mitigation_state[line_id] = "Active"
        self.injected_events.append(preset["label"])
        self._recompute()
        return {"injected": preset["label"], "dashboard": self.get_dashboard()}

    def apply_what_if(self, req: WhatIfRequest) -> dict[str, Any]:
        target = next((item for item in self.enriched_lines if item["line_id"] == req.line_id), None)
        if target is None:
            raise HTTPException(status_code=404, detail=f"Unknown line_id '{req.line_id}'.")

        now_ist = datetime.now(IST_TZ)
        latest_clean = self.cleaned_tables["machine_telemetry"]
        latest_t = latest_clean[latest_clean["line_id"] == req.line_id].iloc[-1]

        new_t = {
            "timestamp": now_ist.strftime("%d/%m/%Y %I:%M %p"),
            "line_id": req.line_id,
            "air_temp_c": round(float(latest_t["air_temp_c"]) + max(0.0, (req.process_temp_c - float(latest_t["process_temp_c"])) * 0.5), 2),
            "process_temp_c": round(float(req.process_temp_c), 2),
            "rpm": float(latest_t["rpm"]),
            "torque_nm": round(float(latest_t["torque_nm"]) + max(0.0, (req.vibration - float(latest_t["vibration"])) * 1.1), 2),
            "tool_wear_min": float(latest_t["tool_wear_min"]),
            "type_code": float(latest_t["type_code"]),
            "volt": float(latest_t["volt"]),
            "pressure": float(latest_t["pressure"]),
            "vibration": round(float(req.vibration), 2),
            "cycle_time_s": float(latest_t["cycle_time_s"]),
            "error1_24h": int(latest_t["error1_24h"]) + (1 if req.vibration >= 48.0 else 0),
            "error2_24h": int(latest_t["error2_24h"]) + (1 if req.process_temp_c >= 41.0 else 0),
            "error3_24h": int(latest_t["error3_24h"]),
            "error4_24h": int(latest_t["error4_24h"]),
            "error5_24h": int(latest_t["error5_24h"]),
            "days_since_maint": float(latest_t["days_since_maint"]),
            "machine_age": float(latest_t["machine_age"]),
            "model_code": float(latest_t["model_code"]),
        }
        self.raw_tables["machine_telemetry"] = pd.concat(
            [self.raw_tables["machine_telemetry"], pd.DataFrame([new_t])], ignore_index=True
        )

        inv_mask = self.raw_tables["material_inventory"]["line_id"] == req.line_id
        self.raw_tables["material_inventory"].loc[inv_mask, "raw_buffer_hours"] = round(float(req.raw_buffer_hours), 2)
        self.raw_tables["material_inventory"].loc[inv_mask, "supplier_delay_hours"] = round(float(req.supplier_delay_hours), 2)

        if req.operator_note.strip():
            new_note = {
                "timestamp": str(int(now_ist.timestamp())),
                "line_id": req.line_id,
                "author_role": "What-If Sim",
                "note_text": req.operator_note.strip(),
            }
            self.raw_tables["operator_notes"] = pd.concat(
                [self.raw_tables["operator_notes"], pd.DataFrame([new_note])], ignore_index=True
            )

        self.mitigation_state[req.line_id] = "Active"
        self._recompute()
        return {"line_id": req.line_id, "dashboard": self.get_dashboard()}

    def advance_time(self, minutes: int = 15) -> dict[str, Any]:
        """Advance plant simulation clock by +15 mins with realistic fluctuating load/cooling waves."""
        self.sim_tick += 1
        self.sim_time = self.sim_time + timedelta(minutes=minutes)
        ts_str = self.sim_time.strftime("%d/%m/%Y %I:%M %p")
        is_surge_wave = (self.sim_tick % 2) == 1

        new_t_rows = []
        new_q_rows = []
        for idx, item in enumerate(self.enriched_lines):
            lid = item["line_id"]
            sev = item["impact"]["severity"]
            latest_t = self.cleaned_tables["machine_telemetry"][
                self.cleaned_tables["machine_telemetry"]["line_id"] == lid
            ].iloc[-1]
            latest_q = self.cleaned_tables["quality_defect_logs"][
                self.cleaned_tables["quality_defect_logs"]["line_id"] == lid
            ].iloc[-1]

            if sev == "Mitigating":
                temp_d, vib_d, torque_d, press_d, scrap_d, err_d = -1.4, -3.5, -5.0, 4.0, -0.7, -1
                tool_d, rpm_d, buf_d, volt_d, cyc_d = -12.0, 30.0, 0.45, 2.0, -0.8
            elif is_surge_wave:
                # Odd ticks: peak shift load / heat buildup / micro-stoppage pressure -> RISK INCREASES
                temp_d, vib_d, torque_d, press_d, scrap_d, err_d = 1.9, 5.2, 6.8, -5.5, 0.95, 1
                tool_d, rpm_d, buf_d, volt_d, cyc_d = 18.0, -48.0, -0.55, -4.5, 1.8
            else:
                # Even ticks: fan cooling / speed throttle / partial buffer transfer -> RISK DECREASES
                temp_d, vib_d, torque_d, press_d, scrap_d, err_d = -1.5, -4.4, -5.6, 4.6, -0.75, -1
                tool_d, rpm_d, buf_d, volt_d, cyc_d = -10.0, 36.0, 0.48, 3.8, -1.4

            # Slightly stagger baseline variance per line while keeping wave direction sharp
            if idx % 2 == 1 and sev != "Mitigating":
                torque_d *= 1.1
                vib_d *= 1.1

            new_t_rows.append(
                {
                    "timestamp": ts_str,
                    "line_id": lid,
                    "air_temp_c": round(float(np.clip(float(latest_t["air_temp_c"]) + temp_d * 0.5, 21.0, 35.0)), 2),
                    "process_temp_c": round(float(np.clip(float(latest_t["process_temp_c"]) + temp_d, 31.0, 46.5)), 2),
                    "rpm": round(float(np.clip(float(latest_t["rpm"]) + rpm_d, 1180.0, 1750.0)), 1),
                    "torque_nm": round(float(np.clip(float(latest_t["torque_nm"]) + torque_d, 28.0, 74.0)), 2),
                    "tool_wear_min": round(float(np.clip(float(latest_t["tool_wear_min"]) + tool_d, 25.0, 235.0)), 1),
                    "type_code": float(latest_t["type_code"]),
                    "volt": round(float(np.clip(float(latest_t["volt"]) + volt_d, 148.0, 195.0)), 2),
                    "pressure": round(float(np.clip(float(latest_t["pressure"]) + press_d, 58.0, 115.0)), 2),
                    "vibration": round(float(np.clip(float(latest_t["vibration"]) + vib_d, 34.0, 68.0)), 2),
                    "cycle_time_s": round(float(np.clip(float(latest_t["cycle_time_s"]) + cyc_d, 22.0, 42.0)), 2),
                    "error1_24h": int(np.clip(int(latest_t["error1_24h"]) + err_d, 0, 4)),
                    "error2_24h": int(latest_t["error2_24h"]),
                    "error3_24h": int(latest_t["error3_24h"]),
                    "error4_24h": int(latest_t["error4_24h"]),
                    "error5_24h": int(latest_t["error5_24h"]),
                    "days_since_maint": float(latest_t["days_since_maint"]),
                    "machine_age": float(latest_t["machine_age"]),
                    "model_code": float(latest_t["model_code"]),
                }
            )
            new_q_rows.append(
                {
                    "timestamp": ts_str,
                    "line_id": lid,
                    "scrap_rate_pct": round(float(np.clip(float(latest_q["scrap_rate_pct"]) + scrap_d, 0.4, 6.2)), 2),
                    "dimensional_variance_mm": float(latest_q["dimensional_variance_mm"]),
                    "raw_downtime_code": str(latest_q["raw_downtime_code"]),
                }
            )
            inv_mask = self.raw_tables["material_inventory"]["line_id"] == lid
            cur_buf = float(self.raw_tables["material_inventory"].loc[inv_mask, "raw_buffer_hours"].iloc[-1])
            self.raw_tables["material_inventory"].loc[inv_mask, "raw_buffer_hours"] = round(
                float(np.clip(cur_buf + buf_d, 0.35, 3.6)), 2
            )

        self.raw_tables["machine_telemetry"] = pd.concat(
            [self.raw_tables["machine_telemetry"], pd.DataFrame(new_t_rows)], ignore_index=True
        )
        self.raw_tables["quality_defect_logs"] = pd.concat(
            [self.raw_tables["quality_defect_logs"], pd.DataFrame(new_q_rows)], ignore_index=True
        )
        self._recompute()
        return {"sim_time": self.sim_time.strftime("%H:%M IST"), "sim_tick": self.sim_tick, "dashboard": self.get_dashboard()}

    def apply_dataset_rows(self, rows: list[dict[str, Any]]) -> dict[str, Any]:
        """Push user-added or user-edited CSV rows directly into the live plant monitor."""
        if not rows:
            raise HTTPException(status_code=400, detail="No rows provided to apply.")

        valid_lines = ["LINE_A", "LINE_B", "LINE_C", "LINE_D"]
        now_ist = self.sim_time + timedelta(minutes=5)
        self.sim_time = now_ist
        applied = 0

        for idx, row in enumerate(rows[-12:]):
            raw_lid = str(row.get("line_id", "")).strip().upper()
            lid = raw_lid if raw_lid in valid_lines else valid_lines[idx % 4]
            latest_t = self.cleaned_tables["machine_telemetry"][
                self.cleaned_tables["machine_telemetry"]["line_id"] == lid
            ].iloc[-1]

            def _num(keys: tuple[str, ...], fallback: float) -> float:
                for k in keys:
                    if k in row and row[k] not in (None, "", "nan"):
                        try:
                            return float(row[k])
                        except (ValueError, TypeError):
                            pass
                return fallback

            proc_t = _num(("temp_c", "process_temp_c", "Process temperature [K]"), float(latest_t["process_temp_c"]))
            if proc_t > 200:
                proc_t -= 273.15  # auto-convert Kelvin from AI4I CSVs!
            vib = _num(("vibration_mms", "vibration", "Vibration"), float(latest_t["vibration"]))
            torque = _num(("torque_nm", "Torque [Nm]"), float(latest_t["torque_nm"]))
            rpm = _num(("rpm", "Rotational speed [rpm]"), float(latest_t["rpm"]))

            new_t = {
                "timestamp": str(row.get("timestamp") or now_ist.strftime("%d/%m/%Y %I:%M %p")),
                "line_id": lid,
                "air_temp_c": round(proc_t - 10.2, 2),
                "process_temp_c": round(proc_t, 2),
                "rpm": round(rpm, 1),
                "torque_nm": round(torque, 2),
                "tool_wear_min": _num(("tool_wear_min", "Tool wear [min]"), float(latest_t["tool_wear_min"])),
                "type_code": float(latest_t["type_code"]),
                "volt": float(latest_t["volt"]),
                "pressure": float(latest_t["pressure"]),
                "vibration": round(vib, 2),
                "cycle_time_s": float(latest_t["cycle_time_s"]),
                "error1_24h": int(latest_t["error1_24h"]) + (1 if vib >= 48.0 else 0),
                "error2_24h": int(latest_t["error2_24h"]) + (1 if proc_t >= 41.0 else 0),
                "error3_24h": int(latest_t["error3_24h"]),
                "error4_24h": int(latest_t["error4_24h"]),
                "error5_24h": int(latest_t["error5_24h"]),
                "days_since_maint": float(latest_t["days_since_maint"]),
                "machine_age": float(latest_t["machine_age"]),
                "model_code": float(latest_t["model_code"]),
            }
            self.raw_tables["machine_telemetry"] = pd.concat(
                [self.raw_tables["machine_telemetry"], pd.DataFrame([new_t])], ignore_index=True
            )

            if "raw_buffer_hours" in row and row["raw_buffer_hours"] not in (None, ""):
                inv_mask = self.raw_tables["material_inventory"]["line_id"] == lid
                self.raw_tables["material_inventory"].loc[inv_mask, "raw_buffer_hours"] = float(row["raw_buffer_hours"])

            if "downtime_code" in row and str(row["downtime_code"]).strip():
                new_q = {
                    "timestamp": now_ist.strftime("%d/%m/%Y %I:%M %p"),
                    "line_id": lid,
                    "scrap_rate_pct": 4.2 if "fail" in str(row["downtime_code"]).lower() else 1.5,
                    "dimensional_variance_mm": 0.14 if "fail" in str(row["downtime_code"]).lower() else 0.05,
                    "raw_downtime_code": str(row["downtime_code"]),
                }
                self.raw_tables["quality_defect_logs"] = pd.concat(
                    [self.raw_tables["quality_defect_logs"], pd.DataFrame([new_q])], ignore_index=True
                )
            self.mitigation_state[lid] = "Active"
            applied += 1

        self._recompute()
        return {"applied_rows": applied, "dashboard": self.get_dashboard()}

    def get_dashboard(self) -> dict[str, Any]:
        return {
            "sim_time": self.sim_time.strftime("%H:%M IST"),
            "sim_tick": self.sim_tick,
            "kpis": self.kpis,
            "lines": self.enriched_lines,
            "model_metrics": self.model_metrics,
            "dataset_stats": self.dataset_stats,
            "downtime_pareto": self.downtime_pareto,
            "ai4i_scatter": self.ai4i_scatter,
            "preprocessing_audit": self.audit.to_dict(),
            "escalations": self.escalations,
            "role_actions": ROLE_PRIMARY_ACTIONS,
            "disruption_presets": [
                {"id": k, "label": v["label"], "line_id": v["line_id"]}
                for k, v in LIVE_DISRUPTION_PRESETS.items()
            ],
            "injected_events": self.injected_events,
        }


app = FastAPI(title="SentinelFlow AI — Predictive Manufacturing DSS", version="2.0.0")
app.mount("/static", StaticFiles(directory=str(BASE_DIR / "static")), name="static")
store = PlantDecisionStore()


def _render_page(namespace: str) -> HTMLResponse:
    html_path = BASE_DIR / "static" / "index.html"
    html = html_path.read_text(encoding="utf-8").replace("__BARBA_NAMESPACE__", namespace)
    return HTMLResponse(content=html)


@app.get("/", response_class=HTMLResponse)
def serve_command_ui() -> HTMLResponse:
    return _render_page("command")


@app.get("/analytics", response_class=HTMLResponse)
def serve_analytics_ui() -> HTMLResponse:
    return _render_page("analytics")


@app.get("/matrix", response_class=HTMLResponse)
def serve_matrix_ui() -> HTMLResponse:
    return _render_page("matrix")


@app.get("/models", response_class=HTMLResponse)
def serve_models_ui() -> HTMLResponse:
    return _render_page("models")


@app.get("/dataset", response_class=HTMLResponse)
def serve_dataset_ui() -> HTMLResponse:
    return _render_page("dataset")


@app.get("/api/dashboard")
def get_dashboard() -> dict[str, Any]:
    return store.get_dashboard()


@app.post("/api/escalate")
def post_escalate(req: EscalateRequest) -> dict[str, Any]:
    return store.escalate(line_id=req.line_id, role=req.role, custom_note=req.custom_note)


@app.post("/api/inject-disruption")
def post_inject_disruption(req: InjectDisruptionRequest) -> dict[str, Any]:
    return store.inject_disruption(preset_id=req.preset_id)


@app.post("/api/what-if")
def post_what_if(req: WhatIfRequest) -> dict[str, Any]:
    return store.apply_what_if(req)


@app.post("/api/advance-time")
def post_advance_time() -> dict[str, Any]:
    return store.advance_time(minutes=15)


@app.post("/api/apply-dataset-to-plant")
def post_apply_dataset_to_plant(req: ApplyDatasetRequest) -> dict[str, Any]:
    return store.apply_dataset_rows(req.rows)


@app.post("/api/reset")
def post_reset() -> dict[str, Any]:
    store.reset()
    return {"status": "reset", "dashboard": store.get_dashboard()}


@app.get("/api/pipeline-health")
def get_pipeline_health() -> dict[str, Any]:
    return {
        "preprocessing_audit": store.audit.to_dict(),
        "model_metrics": store.model_metrics,
        "dataset_stats": store.dataset_stats,
    }


@app.post("/api/analyze-dataset")
def post_analyze_dataset(req: DatasetUploadRequest) -> dict[str, Any]:
    try:
        return analyze_uploaded_csv(filename=req.filename, csv_text=req.csv_text)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@app.post("/api/analyze-sample-dataset")
def post_analyze_sample_dataset(req: SampleDatasetRequest) -> dict[str, Any]:
    filename, csv_text = get_sample_csv_payload(req.sample_id)
    return analyze_uploaded_csv(filename=filename, csv_text=csv_text)


if __name__ == "__main__":
    import uvicorn

    uvicorn.run("app:app", host="127.0.0.1", port=8000, reload=False)
