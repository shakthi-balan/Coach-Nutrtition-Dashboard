"""Plan request/response schemas."""

import uuid
from datetime import datetime
from typing import List, Optional

from pydantic import BaseModel, ConfigDict


class GeneratePlanRequest(BaseModel):
    cal_override: Optional[float] = None  # None → macro engine picks the target
    protein_override: Optional[float] = None
    carb_override: Optional[float] = None
    fat_override: Optional[float] = None
    week_no: int = 1


# ── Structured plan content (what the LLM returns, and what the Excel export
# reads directly — no lossy re-parsing of freeform text in between) ──────────

class MealItem(BaseModel):
    food: str
    protein_g: Optional[float] = None
    carb_g: Optional[float] = None
    fat_g: Optional[float] = None
    calories: Optional[float] = None


class MealSection(BaseModel):
    label: str  # e.g. "Breakfast (Post workout)", "Lunch", "Evening Snack", "Dinner"
    items: List[MealItem] = []
    note: Optional[str] = None  # e.g. "Example: Spinach, Broccoli, Cucumber..."


class SupplementItem(BaseModel):
    name: str
    frequency: str = ""


class GeneratedPlanContent(BaseModel):
    meals: List[MealSection]
    supplements: List[SupplementItem] = []
    health_advisory: Optional[str] = None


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
    plan_data: Optional[dict] = None
    model_used: str
    status: str
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)
