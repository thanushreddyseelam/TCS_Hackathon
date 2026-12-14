"""Machine schemas."""

from __future__ import annotations

from pydantic import BaseModel, Field


class MachineSummary(BaseModel):
    machine_id: str
    source_dataset: str
    model: str
    age: int
    latest_timestamp: str
    volt: float
    rotate: float
    pressure: float
    vibration: float
    hours_since_last_maint: float
    error_count_48h: int
    failure_probability: float
    anomaly_score: float
    is_anomaly: bool
    machine_health_index: float
    risk_score: float
    risk_level: str


class MachineDetail(MachineSummary):
    recent_telemetry: list[dict] = Field(default_factory=list)
    maintenance_history: list[dict] = Field(default_factory=list)
    error_history: list[dict] = Field(default_factory=list)
    failure_history: list[dict] = Field(default_factory=list)
    root_cause_analysis: dict = Field(default_factory=dict)
    business_impact_estimate: dict = Field(default_factory=dict)
    recommendations: list[dict] = Field(default_factory=list)
