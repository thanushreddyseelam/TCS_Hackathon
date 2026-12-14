"""Alert schemas."""

from __future__ import annotations

from typing import Literal
from pydantic import BaseModel


class AlertStatusUpdate(BaseModel):
    status: Literal["ACTIVE", "ACKNOWLEDGED", "RESOLVED"]
