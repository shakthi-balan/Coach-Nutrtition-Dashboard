"""CSV import service.

Handles two CSV formats:
  1. Simple format (simple_clients.csv): basic column names like first_name, email, etc.
  2. Onboarding form format (Google Form export): full question text as headers.

Upsert key is email — re-importing the same file is idempotent.
"""

import csv
import io
import re
from typing import Dict, List, Optional

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.client import Client

# ---------------------------------------------------------------------------
# Simple CSV field map (original format)
# ---------------------------------------------------------------------------
_SIMPLE_MAP: Dict[str, str] = {
    "first_name": "first_name",
    "firstname": "first_name",
    "last_name": "last_name",
    "lastname": "last_name",
    "email": "email",
    "height_cm": "height_cm",
    "height": "height_cm",
    "weight_kg": "weight_kg",
    "weight": "weight_kg",
    "diet_type": "diet_type",
    "diet": "diet_type",
    "meals_per_day": "meals_per_day",
    "meals": "meals_per_day",
    "goal": "goal",
    "medical_condition": "medical_condition",
    "medical": "medical_condition",
    "conditions": "medical_condition",
}

# ---------------------------------------------------------------------------
# Onboarding form column names → client field
# These are the exact question strings from the Google Form export.
# ---------------------------------------------------------------------------
_FORM_CORE_MAP: Dict[str, str] = {
    "first name": "first_name",
    "last name": "last_name",
    "email": "email",
    "email address": "email",
    "height (in cm)": "height_cm",
    "current weight (in kg)": "weight_kg",
    "are you a vegetarian / non-vegetarian / eggetarian / vegan?": "diet_type",
    "how many meals can you have in a day? (3/4/5)": "meals_per_day",
}

# Goal column (long text key)
_FORM_GOAL_KEY = "what’s your fitness goal? please explain in detail (fat loss/muscle gain/better lifestyle)"

# Medical condition columns — we combine past history + current condition
_FORM_MEDICAL_PAST_KEY = "any medical condition history? if yes, please mention all details & attach the reports on whatsapp (if any)"
_FORM_MEDICAL_NOW_KEY  = "do you have any medical conditions at present? if yes, please mention all details & attach the reports done over whatsapp (if any) :"

# Rich intake fields to capture into intake JSON (label → intake key)
_FORM_INTAKE_MAP: Dict[str, str] = {
    "age": "age",
    "gender": "gender",
    "city": "city",
    "state or province": "state",
    "country": "country",
    "instagram id": "instagram",
    "phone number": "phone",
    "timezone": "timezone",
    "date of birth": "date_of_birth",
    "occupation": "occupation",
    "body fat percentage (if known)": "body_fat_pct",
    "how does your day look like currently i.e. what do you do throughout the day? please explain in detail :": "daily_routine",
    "according to you, what change in your routine is an absolute must right now and you are not able to implement?": "must_change",
    "rate your current fitness level on a scale of 1-10 ": "fitness_level",
    "challenges you face to stay fit :": "fitness_challenges",
    "where do you prefer to workout?": "workout_location",
    "if home workout, mention if you have any equipments:": "home_equipment",
    "how many days in a week can you train? with 100% accuracy :": "training_days_per_week",
    "what do you expect from your coach?": "coach_expectations",
    "your target weight?": "target_weight",
    "how disciplined are you? score it out of 10 :": "discipline_score",
    "how motivated are you? score it out of 10 :": "motivation_score",
    "what forms of training have you done before?": "past_training",
    "have you ever followed a diet plan?": "past_diet_plan",
    "are you allergic to any food? if yes, mention : ": "food_allergies",
    "any digestive issues? (bloating / constipation / uneasiness etc)\nif any, please mention in detail.": "digestive_issues",
    "your least favourite food?": "disliked_foods",
    "mention the list of the most common foods you eat :": "common_foods",
    "choose your solid daily protein options : select atleast 3 options": "protein_sources",
    "how many caffeinated drinks do you consume per day? \ncoffee / soft drink/energy drinks etc. :": "caffeine_intake",
    "how often do you consume alcohol?": "alcohol_frequency",
    "how many litres of water do you consume each day?": "water_intake_litres",
    "how often do you smoke?": "smoking_frequency",
    "are you consuming any supplementation? if yes, mention all :": "supplements",
    "any current injury? if yes, please mention all details : (how, when & restrictions)": "current_injuries",
    "any injuries from the past? if yes, mention in detail (how, when & if you've recovered) :": "past_injuries",
    "are you on any medication? if yes, mention :": "medications",
    "are your menstrual cycle on track? (for females)": "menstrual_cycle",
    "how many hours do you sleep daily? & mention the quality of sleep :": "sleep",
    "level of stress currently. (score out of 10): ": "stress_level",
    "what are your major stressors?\n": "stressors",
    "what’s your current exercise routing?": "current_exercise",
    "how frequent it is?": "exercise_frequency",
    "what time of the day will you be working out?": "workout_time",
    "what kind of training excites you more?": "preferred_training",
    "your least favourite exercise / training routine?": "disliked_exercise",
    "your current eating routine. please mention in detail :": "current_eating_routine",
    "how many calories do you eat in a day? if known :": "current_calories",
    "any addiction history? (smoke / alcohol / drugs etc) if yes, mention :": "addiction_history",
    "apart from everything mentioned, is there anything you want me to know?": "additional_notes",
}


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _is_form_csv(headers: List[str]) -> bool:
    """Detect onboarding form CSV by the presence of its characteristic headers."""
    headers_lower = {h.lower().strip() for h in headers}
    return "height (in cm)" in headers_lower or "current weight (in kg)" in headers_lower


def _parse_meals(raw: str) -> Optional[int]:
    """Extract the first integer from a free-text meals answer.

    Examples: "3-4 depending on..." → 3, "Any number" → None, "4" → 4.
    """
    if not raw or not raw.strip():
        return None
    nums = re.findall(r"\d+", raw)
    return int(nums[0]) if nums else None


def _combine_medical(past: str, current: str) -> Optional[str]:
    """Combine historical and current medical conditions into one field.

    Returns None if both are empty / negative answers.
    """
    negative = {"no", "none", "nil", "na", "n/a", "-", ""}
    parts = []
    for val in (past, current):
        cleaned = val.strip()
        if cleaned.lower().rstrip(".") not in negative:
            parts.append(cleaned)
    return "; ".join(parts) if parts else None


def _normalise_goal(raw: str) -> str:
    """Trim goal text to fit the 255-char DB column."""
    return raw.strip()[:255]


# ---------------------------------------------------------------------------
# Row parsers
# ---------------------------------------------------------------------------

def _parse_simple_row(row: Dict[str, str]) -> dict:
    data: dict = {}
    for raw_key, value in row.items():
        field = _SIMPLE_MAP.get(raw_key.strip().lower())
        if field and value.strip():
            data[field] = value.strip()

    for float_field in ("height_cm", "weight_kg"):
        if float_field in data:
            try:
                data[float_field] = float(data[float_field])
            except ValueError:
                del data[float_field]

    if "meals_per_day" in data:
        parsed = _parse_meals(data["meals_per_day"])
        if parsed is not None:
            data["meals_per_day"] = parsed
        else:
            del data["meals_per_day"]

    return data


def _parse_form_row(row: Dict[str, str]) -> dict:
    """Parse a row from the Google Form export."""
    # Build a lowercase lookup for the row keys once.
    lowered: Dict[str, str] = {k.lower().strip(): v for k, v in row.items()}

    data: dict = {}

    # --- Core structured fields ---
    for question_lower, field in _FORM_CORE_MAP.items():
        val = lowered.get(question_lower, "").strip()
        if val:
            data[field] = val

    # Strip whitespace from names
    for name_field in ("first_name", "last_name"):
        if name_field in data:
            data[name_field] = data[name_field].strip()

    # Numeric coercions
    for float_field in ("height_cm", "weight_kg"):
        if float_field in data:
            nums = re.findall(r"[\d.]+", data[float_field])
            if nums:
                try:
                    data[float_field] = float(nums[0])
                except ValueError:
                    del data[float_field]
            else:
                del data[float_field]

    # Meals per day — parse free text
    if "meals_per_day" in data:
        parsed = _parse_meals(data["meals_per_day"])
        if parsed is not None:
            data["meals_per_day"] = parsed
        else:
            del data["meals_per_day"]

    # Goal — use the full text, trim to 255 chars
    goal_raw = lowered.get(_FORM_GOAL_KEY, "").strip()
    if goal_raw:
        data["goal"] = _normalise_goal(goal_raw)

    # Medical condition — combine past history + current
    past   = lowered.get(_FORM_MEDICAL_PAST_KEY, "")
    current = lowered.get(_FORM_MEDICAL_NOW_KEY, "")
    combined = _combine_medical(past, current)
    if combined:
        data["medical_condition"] = combined[:500]

    # Use primary Email column; fall back to Email Address if empty
    if not data.get("email"):
        email_addr = lowered.get("email address", "").strip()
        if email_addr:
            data["email"] = email_addr

    # --- Intake JSON: all the rich context fields ---
    intake: dict = {}
    for question_lower, intake_key in _FORM_INTAKE_MAP.items():
        val = lowered.get(question_lower, "").strip()
        if val:
            intake[intake_key] = val

    # Add raw goal to intake for completeness
    if goal_raw:
        intake["goal_raw"] = goal_raw

    if intake:
        data["intake"] = intake

    return data


# ---------------------------------------------------------------------------
# Public entry point
# ---------------------------------------------------------------------------

async def import_csv(file_bytes: bytes, session: AsyncSession) -> List[Client]:
    """Parse CSV bytes (any supported format) and upsert client profiles."""
    text = file_bytes.decode("utf-8-sig")
    reader = csv.DictReader(io.StringIO(text))
    headers = reader.fieldnames or []
    use_form_parser = _is_form_csv(headers)

    clients: List[Client] = []
    for row in reader:
        data = _parse_form_row(row) if use_form_parser else _parse_simple_row(row)
        if not data.get("first_name"):
            continue  # skip rows with no name

        email = data.get("email")
        existing: Optional[Client] = None
        if email:
            result = await session.execute(select(Client).where(Client.email == email))
            existing = result.scalar_one_or_none()

        if existing:
            for key, value in data.items():
                setattr(existing, key, value)
            clients.append(existing)
        else:
            client = Client(**data)
            session.add(client)
            clients.append(client)

    await session.commit()
    return clients
