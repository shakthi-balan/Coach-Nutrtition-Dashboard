"""Builds an .xlsx workbook for a single generated nutrition plan.

Reads the plan's structured `plan_data` (meals/items/macros/supplements/health
advisory) directly — no re-parsing of freeform text — so every field the LLM
generated makes it into the spreadsheet. Falls back to a minimal notice for
older plan rows generated before `plan_data` existed.
"""

from app.models.client import Client
from app.models.plan import NutritionPlan
from app.services.meal_plan_to_excel import build_excel_bytes


def build_plan_workbook(client: Client, plan: NutritionPlan) -> bytes:
    client_info = {
        "client_name": f"{client.first_name} {client.last_name}".strip(),
        "diet_type": client.diet_type,
        "goal": client.goal,
        "medical_condition": client.medical_condition,
    }
    targets = {
        "calories": plan.cal_target,
        "protein_g": plan.protein_g,
        "carb_g": plan.carb_g,
        "fat_g": plan.fat_g,
    }
    plan_data = plan.plan_data or {
        "meals": [],
        "supplements": [],
        "health_advisory": (
            "This plan was generated before structured export support was added — "
            "regenerate it to get a full spreadsheet."
        ),
        "totals": {},
    }

    return build_excel_bytes(plan_data, client_info, targets)
