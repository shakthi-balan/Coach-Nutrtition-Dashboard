"""Anthropic API wrapper for meal plan generation.

Keeps all model-interaction logic in one place so tests can mock it cleanly.
The prompt is fully deterministic given the inputs; the LLM only writes meals,
per-item macros, supplement suggestions, and (optionally) a one-line health
advisory. It must return JSON — not prose — so the result can flow straight
into the DB and the Excel export with no lossy regex re-parsing in between.
"""

import json
import re
from typing import Tuple

import anthropic
from pydantic import ValidationError

from app.config import settings
from app.schemas.plan import GeneratedPlanContent
from app.services.macro_engine import MacroTargets

_MODEL = "claude-sonnet-4-6"

_MEAL_LABELS = ["Breakfast (Post workout)", "Lunch", "Evening Snack", "Dinner"]

_JSON_SCHEMA = """{
  "meals": [
    {
      "label": "Breakfast (Post workout)",
      "items": [
        {"food": "1 Whole egg + 2 egg White / Half scoop plant protein", "protein_g": 13, "carb_g": 0, "fat_g": 5, "calories": 110}
      ],
      "note": "Example: Spinach, Broccoli, Cucumber, Green beans etc"
    },
    {"label": "Lunch", "items": [...], "note": "..."},
    {"label": "Evening Snack", "items": [...], "note": null},
    {"label": "Dinner", "items": [...], "note": "..."}
  ],
  "supplements": [
    {"name": "Vit D3 60k IU (Post lunch)", "frequency": "Week 1: one capsule alternate days x3, Week 2 onwards one capsule weekly x5"}
  ],
  "health_advisory": "One short sentence tied to the client's medical condition, or null if none was given."
}"""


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
Generate a practical single fixed repetitive meal plan for the whole week — just generate for 1 day.
Use exactly these 4 meal sections, in order: {", ".join(_MEAL_LABELS)}.
Each food item should be a real food with a realistic (uncooked, unless stated) portion.
Provide alternatives for Protein and Carb sources within the same item string (e.g. "Food A / Food B"), and give per-item macros for that combined line.
Avoid processed foods; keep meals simple and practical. Use common Indian foods and recipes, but be creative and avoid repetition.
A non-macro line (like a veggie serving with no fixed macros, e.g. "120g Sauteed Green Veggies") can omit protein_g/carb_g/fat_g/calories (use null) — put such lines in the section's "note" field instead of "items" if they're just a serving suggestion with no meaningful calories.

Client: {client_name}
Goal: {goal}
Diet: {diet_type}
Meals per day: {meals}
Medical conditions: {medical}{extra_section}

Daily macro targets (non-negotiable — the sum of all item macros across meals should land close to these):
  Calories : {targets.cal_target} kcal
  Protein  : {targets.protein_g} g
  Carbs    : {targets.carb_g} g
  Fat      : {targets.fat_g} g

Also suggest 1-3 supplement lines (name + frequency) appropriate for this client, informed by
"Current supplementation" above if given — keep frequencies simple and safe (e.g. common Vit D3 /
B12 / protein powder dosing), not clinical/prescriptive.

If medical conditions were given, also return a one-sentence "health_advisory" — general lifestyle
advice (sleep, stress, meal timing), never diagnostic or medication-related. Otherwise return null.

Respond with ONLY valid JSON matching exactly this shape (no markdown fences, no commentary):

{_JSON_SCHEMA}"""


def _extract_json(raw: str) -> dict:
    """Best-effort extraction of a JSON object from the model's raw text.

    Models frequently wrap JSON in ```json fences even when told not to;
    strip those, then fall back to the outermost {{...}} span.
    """
    text = raw.strip()
    fence = re.match(r"^```(?:json)?\s*(.*?)\s*```$", text, re.S)
    if fence:
        text = fence.group(1).strip()

    try:
        return json.loads(text)
    except json.JSONDecodeError:
        pass

    start, end = text.find("{"), text.rfind("}")
    if start != -1 and end != -1 and end > start:
        return json.loads(text[start : end + 1])

    raise ValueError("Model response did not contain valid JSON.")


async def generate_plan(
    client_name: str, targets: MacroTargets, client_info: dict
) -> Tuple[GeneratedPlanContent, str]:
    """Call Anthropic and return (structured_plan_content, model_used).

    Raises ValueError if ANTHROPIC_API_KEY is not configured, the API call
    fails, or the model's response can't be parsed into GeneratedPlanContent.
    """
    if not settings.ANTHROPIC_API_KEY:
        raise ValueError(
            "ANTHROPIC_API_KEY is not set. Add it to backend/.env to enable plan generation."
        )

    client = anthropic.AsyncAnthropic(api_key=settings.ANTHROPIC_API_KEY)
    try:
        message = await client.messages.create(
            model=_MODEL,
            max_tokens=4096,
            messages=[{"role": "user", "content": _build_prompt(client_name, targets, client_info)}],
        )
    except anthropic.AuthenticationError as exc:
        raise ValueError(
            "Anthropic rejected the configured ANTHROPIC_API_KEY. Check backend/.env."
        ) from exc
    except anthropic.APIError as exc:
        raise ValueError(f"Anthropic API error: {exc}") from exc

    raw_text = message.content[0].text
    try:
        payload = _extract_json(raw_text)
        content = GeneratedPlanContent.model_validate(payload)
    except (ValueError, json.JSONDecodeError, ValidationError) as exc:
        raise ValueError(f"Model did not return a valid structured plan: {exc}") from exc

    return content, message.model
