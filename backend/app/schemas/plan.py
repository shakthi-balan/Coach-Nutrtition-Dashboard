"""Plan request/response schemas."""

import uuid
from datetime import datetime
from typing import Optional

from pydantic import BaseModel, ConfigDict


class GeneratePlanRequest(BaseModel):
    cal_override: Optional[float] = None  # None → macro engine picks the target
    protein_override: Optional[float] = None
    carb_override: Optional[float] = None
    fat_override: Optional[float] = None
    week_no: int = 1


class PlanRead(BaseModel):
    id: uuid.UUID
    client_id: uuid.UUID
    created_by: uuid.UUID
    week_no: int
    cal_target: float
    protein_g: float
    carb_g: float
    fat_g: float
    plan_text: str
    model_used: str
    status: str
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)
