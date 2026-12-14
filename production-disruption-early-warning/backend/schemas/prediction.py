"""Prediction and What-If Simulation schemas."""

from __future__ import annotations

from typing import Literal
from pydantic import BaseModel, Field


class PredictionAnalyzeRequest(BaseModel):
    mode: Literal["machine_telemetry", "ai4i_process", "production_line"] = "machine_telemetry"
    entity_id: str = "MS_M015"
    # Machine telemetry inputs (Microsoft PdM compatible)
    volt: float = Field(170.0, ge=50.0, le=350.0)
    rotate: float = Field(445.0, ge=50.0, le=900.0)
    pressure: float = Field(102.0, ge=20.0, le=250.0)
    vibration: float = Field(42.0, ge=5.0, le=120.0)
    error_count_24h: float = Field(0.0, ge=0.0, le=50.0)
    error_count_48h: float = Field(0.0, ge=0.0, le=100.0)
    hours_since_last_maint: float = Field(180.0, ge=0.0, le=5000.0)
    machine_age: float = Field(10.0, ge=0.0, le=50.0)
    model_code: int = Field(2, ge=1, le=4)
    # AI4I process inputs
    air_temperature_k: float = Field(300.0, ge=280.0, le=330.0)
    process_temperature_k: float = Field(310.0, ge=290.0, le=350.0)
    rotational_speed_rpm: float = Field(1500.0, ge=500.0, le=4000.0)
    torque_nm: float = Field(40.0, ge=1.0, le=120.0)
    tool_wear_min: float = Field(100.0, ge=0.0, le=400.0)
    product_type_code: int = Field(1, ge=0, le=2)
    # Production line operational inputs
    oee_overall: float = Field(0.76, ge=0.05, le=1.0)
    equipment_condition_score: float = Field(7.2, ge=1.0, le=10.0)
    absenteeism_rate_pct: float = Field(6.0, ge=0.0, le=80.0)
    workforce_availability_ratio: float = Field(0.94, ge=0.2, le=1.2)
    material_availability_ratio: float = Field(0.98, ge=0.1, le=1.5)
    demand_pressure_ratio: float = Field(1.0, ge=0.5, le=2.0)
    defect_rate_ppm: float = Field(3200.0, ge=0.0, le=200000.0)
    estimated_downtime_hours: float = Field(2.0, ge=0.0, le=72.0)


class WhatIfSimulationRequest(BaseModel):
    line_id: str = "LINE-001"
    machine_id: str = "MS_M015"
    additional_downtime_hours: float = Field(1.5, ge=0.0, le=48.0)
    workforce_availability_pct: float = Field(92.0, ge=30.0, le=110.0)
    material_availability_pct: float = Field(95.0, ge=15.0, le=130.0)
    production_demand_multiplier: float = Field(1.0, ge=0.6, le=1.8)
    process_temperature_k: float = Field(310.5, ge=295.0, le=340.0)
    vibration_rms: float = Field(41.0, ge=10.0, le=110.0)
    hours_since_last_maint: float = Field(220.0, ge=0.0, le=2000.0)


class ScenarioReplayRequest(BaseModel):
    scenario_id: int = Field(1, ge=1, le=5)
    step: int = Field(5, ge=1, le=10)
