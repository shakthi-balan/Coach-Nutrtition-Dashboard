"""Client request/response schemas."""

import uuid
from datetime import datetime
from typing import Optional

from pydantic import BaseModel, ConfigDict


class ClientRead(BaseModel):
    id: uuid.UUID
    first_name: str
    last_name: str
    email: Optional[str]
    height_cm: Optional[float]
    weight_kg: Optional[float]
    diet_type: Optional[str]
    meals_per_day: Optional[int]
    goal: Optional[str]
    medical_condition: Optional[str]
    intake: Optional[dict]
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)


class AssignRequest(BaseModel):
    coach_id: uuid.UUID
