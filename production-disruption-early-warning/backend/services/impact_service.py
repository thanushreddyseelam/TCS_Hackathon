"""Business impact estimation service."""

from __future__ import annotations

from typing import Any

from src.intelligence.business_impact import FinancialAssumptions, estimate_business_impact


def compute_impact(
    disruption_probability: float,
    estimated_downtime_hours: float,
    defect_rate: float = 0.015,
    material_shortage_units: int = 0,
    workforce_deficit_workers: int = 0,
    expected_units_per_hour: float = 120.0,
) -> dict[str, Any]:
    assumptions = FinancialAssumptions(expected_units_per_hour=expected_units_per_hour)
    return estimate_business_impact(
        disruption_probability=disruption_probability,
        estimated_downtime_hours=estimated_downtime_hours,
        defect_rate=defect_rate,
        material_shortage_units=material_shortage_units,
        workforce_deficit_workers=workforce_deficit_workers,
        assumptions=assumptions,
    )
