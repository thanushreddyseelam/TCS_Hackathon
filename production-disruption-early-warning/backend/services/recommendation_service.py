"""Recommendation service wrapping deterministic safety & operational rules."""

from __future__ import annotations

from typing import Any

from src.intelligence.recommendations import generate_recommendations


def get_actions(
    entity_id: str,
    risk_level: str,
    probable_factors: list[dict[str, Any]],
    context: dict[str, Any] | None = None,
) -> list[dict[str, Any]]:
    return generate_recommendations(
        entity_id=entity_id,
        risk_level=risk_level,
        probable_factors=probable_factors,
        context=context,
    )
