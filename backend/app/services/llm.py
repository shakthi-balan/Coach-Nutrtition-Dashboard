"""Anthropic API wrapper for meal plan generation.

Keeps all model-interaction logic in one place so tests can mock it cleanly.
The prompt is fully deterministic given the inputs; the LLM only writes meals.
"""

from typing import Tuple

import anthropic

from app.config import settings
from app.services.macro_engine import MacroTargets

_MODEL = "claude-sonnet-4-6"


def _build_prompt(client_name: str, targets: MacroTargets, client_info: dict) -> str:
    goal      = client_info.get("goal") or "general health"
    diet_type = client_info.get("diet_type") or "no restriction"
    meals     = client_info.get("meals_per_day") or 3
    medical   = client_info.get("medical_condition") or "None"

    # Pull extra context from intake JSON if available
    intake = client_info.get("intake") or {}
    allergies    = intake.get("food_allergies", "")
    proteins     = intake.get("protein_sources", "")
    common_foods = intake.get("common_foods", "")
    disliked     = intake.get("disliked_foods", "")
    supplements  = intake.get("supplements", "")
    injuries     = intake.get("current_injuries", "") or intake.get("past_injuries", "")
    sleep        = intake.get("sleep", "")
    stress       = intake.get("stress_level", "")

    # Only include sections that have data, to keep the prompt concise
    extra_lines = []
    if allergies:
        extra_lines.append(f"Food allergies / intolerances: {allergies}")
    if proteins:
        extra_lines.append(f"Preferred protein sources: {proteins}")
    if common_foods:
        extra_lines.append(f"Common foods they eat: {common_foods}")
    if disliked:
        extra_lines.append(f"Foods to avoid (disliked): {disliked}")
    if supplements:
        extra_lines.append(f"Current supplementation: {supplements}")
    if injuries:
        extra_lines.append(f"Injuries / restrictions: {injuries}")
    if sleep:
        extra_lines.append(f"Sleep: {sleep}")
    if stress:
        extra_lines.append(f"Stress level (out of 10): {stress}")

    extra_section = ("\n\nAdditional context:\n" + "\n".join(f"  - {l}" for l in extra_lines)) if extra_lines else ""

    return f"""You are a professional Indian nutrition coach, an expert in calorie and macro counting. 
    Generate a practical single fixed repetetive meal plan for whole week. Just generate for 1 day. 
    Should have 4 meals in the play - breakfast, lunch,evening snack, dinner. 
    Each meal should be a real food with realistic portions. 
    Provide alternatives for Protein and Carb sources. 
    Avoid processed foods, and keep meals simple and practical.
    Calories based on cooked portions, not raw. 
    Use common Indian foods and recipes, but be creative and avoid repetition.
Client: {client_name}
Goal: {goal}
Diet: {diet_type}
Meals per day: {meals}
Medical conditions: {medical}{extra_section}

Daily macro targets (non-negotiable — do not alter these values):
  Calories : {targets.cal_target} kcal
  Protein  : {targets.protein_g} g
  Carbs    : {targets.carb_g} g
  Fat      : {targets.fat_g} g

Instructions:
- Respect the diet type, allergies, and food preferences strictly.
- Keep meals simple and practical — real foods, realistic portions.
- Format each day as:

example: 

Week "X"
plan: 
water intake : 4L is must
Waking up: 500ml Luke warm water with lemon (Lemon is optional)
Before 2PM :Black coffee OR Tea OR Diet coke (Optional)
Intra-workout : ORS / Salted Lemon Water / Coconut Lemon Water
Pre-workout / Breakfast: Beetroot / Pomegranate Smoothie / Raw

( Breakfast): [food1(portion) or Food2(potion)
( Lunch): [food1(portion) or Food2(potion)
( Evening Snack) : [food1(portion) or Food2(potion)
( Dinner ): [food1(portion) or Food2(potion)

Supplements: 


...

One line per meal. Be concise."""


async def generate_plan(
    client_name: str, targets: MacroTargets, client_info: dict
) -> Tuple[str, str]:
    """Call Anthropic and return (plan_text, model_used).

    Raises ValueError if ANTHROPIC_API_KEY is not configured.
    """
    if not settings.ANTHROPIC_API_KEY:
        raise ValueError(
            "ANTHROPIC_API_KEY is not set. Add it to backend/.env to enable plan generation."
        )

    client = anthropic.AsyncAnthropic(api_key=settings.ANTHROPIC_API_KEY)
    message = await client.messages.create(
        model=_MODEL,
        max_tokens=4096,
        messages=[{"role": "user", "content": _build_prompt(client_name, targets, client_info)}],
    )
    return message.content[0].text, message.model
