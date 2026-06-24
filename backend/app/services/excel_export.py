"""Builds an .xlsx workbook for a single generated nutrition plan.

Uses the formatted layout from meal_plan_to_excel, enriched with client/plan
metadata when the plan text doesn't include them.
"""

from app.models.client import Client
from app.models.plan import NutritionPlan
from app.services.meal_plan_to_excel import build_excel_bytes, parse_txt_content


def _macros_from_plan(plan: NutritionPlan) -> list[dict]:
    return [
        {"metric": "Calories", "target": f"{plan.cal_target:g} kcal", "estimated": ""},
        {"metric": "Protein", "target": f"{plan.protein_g:g} g", "estimated": ""},
        {"metric": "Carbs", "target": f"{plan.carb_g:g} g", "estimated": ""},
        {"metric": "Fat", "target": f"{plan.fat_g:g} g", "estimated": ""},
    ]


def build_plan_workbook(client: Client, plan: NutritionPlan) -> bytes:
    data = parse_txt_content(plan.plan_text)

    if not data["client_name"]:
        data["client_name"] = f"{client.first_name} {client.last_name}".strip()

    if not data["macros"]:
        data["macros"] = _macros_from_plan(plan)

    return build_excel_bytes(data)
