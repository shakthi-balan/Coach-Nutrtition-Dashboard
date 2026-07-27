"""Deterministic, non-LLM parts of a nutrition plan, plus a plain-text renderer.

Mirrors the coach's existing Excel template (see /sampledata reference PDFs):
water intake / wake-up / pre-workout boilerplate, the nutrition guidelines
block, and the food substitute guide are identical across every real-world
sample the coach uses — so they're fixed here rather than left to the LLM,
the same way macro_engine keeps the numbers deterministic. Only meals,
supplements, and the health advisory come from the model.

Both `render_plan_text` (shown on screen) and the Excel export build on this
module, so the two views can never drift apart.
"""

from typing import Optional

from app.schemas.plan import GeneratedPlanContent
from app.services.macro_engine import MacroTargets

INTRO_SECTIONS = [
    ("Daily water intake:", "4L is must"),
    ("Waking up:", "500ml Luke warm water with lemon (Lemon is optional)"),
    ("Before 2PM :", "Black coffee OR Tea OR Diet coke (Optional)"),
    ("Intra-workout :", "ORS / Salted Lemon Water / Coconut Lemon Water"),
    ("Pre-workout / Breakfast:", "Beetroot / Pomegranate Smoothie / Raw"),
]

_GUIDELINES_TAIL = [
    "Use a food weighing machine",
    "Build a good relationship with the food & not guilt trips",
    "All the mentioned quantities are uncooked portions",
    "Oil / Ghee should not exceed one tablespoon (15ml)",
    "Spices you can add as per your taste & preferences",
    "Avoid foods that are fried (oily), high in sugar, high in preservatives",
    "You can add as many veggies as you want to as those are negligible calories",
    "You can be a little flexible with the nutrition",
    "Moderation is the key",
    "Use Healthyfyme / myfitnesspal / cronometer app for calorie tracking",
]

_SUBSTITUTE_GUIDE = {
    "vegan": {
        "Protein": "Tofu / Soya Chunks / Tempeh / Lentils / Chickpeas / Plant Protein",
        "Carbs": "Rice / Chapati / Whole Wheat Bread / Pasta / Aata Noodles / Poha",
        "Fats": "Almonds / Cashew / Walnut / Peanuts",
        "Fiber": "Veggies (Boiled/Sauteed) / Apple / Banana / Guava / Grapes / Papaya / Mango (Fruits only Raw)",
    },
    "vegetarian": {
        "Protein": "Eggs / Low-Fat Paneer / Tofu / Soya Chunks / Tempeh / Yogurt / Curd / Milk / Whey / Plant Protein",
        "Carbs": "Rice / Chapati / Whole Wheat Bread / Pasta / Aata Noodles / Poha",
        "Fats": "Almonds / Cashew / Walnut / Peanuts",
        "Fiber": "Veggies (Boiled/Sauteed) / Apple / Banana / Guava / Grapes / Papaya / Mango (Fruits only Raw)",
    },
    "default": {
        "Protein": "Chicken / Fish / Prawns / Eggs / Low-Fat Paneer / Tofu / Soya Chunks / Tempeh / Yogurt / Curd / Milk / Whey / Plant Protein",
        "Carbs": "Rice / Chapati / Whole Wheat Bread / Pasta / Aata Noodles / Poha",
        "Fats": "Almonds / Cashew / Walnut / Peanuts",
        "Fiber": "Veggies (Boiled/Sauteed) / Apple / Banana / Guava / Grapes / Papaya / Mango (Fruits only Raw)",
    },
}


def _goal_category(goal: Optional[str]) -> str:
    goal_lower = (goal or "").lower()
    if any(kw in goal_lower for kw in ("loss", "cut", "lean")):
        return "deficit"
    if any(kw in goal_lower for kw in ("muscle", "gain", "bulk")):
        return "surplus"
    return "maintenance"


def nutrition_guidelines(goal: Optional[str]) -> list[str]:
    category = _goal_category(goal)
    first_line = {
        "deficit": "Should be at a caloric deficit",
        "surplus": "Should be at a caloric surplus",
        "maintenance": "Should be around your maintenance calories",
    }[category]
    return [first_line] + _GUIDELINES_TAIL


def substitute_guide(diet_type: Optional[str]) -> dict[str, str]:
    key = (diet_type or "").strip().lower()
    return _SUBSTITUTE_GUIDE.get(key, _SUBSTITUTE_GUIDE["default"])


def checkpoints(goal: Optional[str], cal_target: float) -> str:
    """A simple descending-calorie checkpoint ladder for cut-style goals.

    This is a best-effort heuristic (three ~150kcal step-downs ending in a
    "Reverse" phase), not a substitute for coaching judgement — matches the
    reference template's format, left blank otherwise.
    """
    if _goal_category(goal) != "deficit":
        return ""
    step = 150
    points = [round(cal_target - step * i) for i in range(3)]
    return " - ".join(str(p) for p in points) + " - Reverse"


def sum_macros(content: GeneratedPlanContent) -> dict[str, float]:
    totals = {"protein_g": 0.0, "carb_g": 0.0, "fat_g": 0.0, "calories": 0.0}
    for meal in content.meals:
        for item in meal.items:
            totals["protein_g"] += item.protein_g or 0
            totals["carb_g"] += item.carb_g or 0
            totals["fat_g"] += item.fat_g or 0
            totals["calories"] += item.calories or 0
    return {k: round(v, 1) for k, v in totals.items()}


def render_plan_text(
    client_name: str,
    targets: MacroTargets,
    client_info: dict,
    content: GeneratedPlanContent,
) -> str:
    """Plain-text rendering for on-screen display — built from the exact same
    structured data as the Excel export, so the two views always agree."""
    totals = sum_macros(content)
    lines = [f"{client_name}'s Nutrition Plan", ""]

    for label, text in INTRO_SECTIONS:
        lines.append(label)
        lines.append(f"  {text}")

    for meal in content.meals:
        lines.append("")
        lines.append(f"{meal.label}:")
        for item in meal.items:
            macro_bits = []
            if item.calories is not None:
                macro_bits.append(f"{item.calories:g} cal")
            if item.protein_g is not None:
                macro_bits.append(f"P {item.protein_g:g}g")
            if item.carb_g is not None:
                macro_bits.append(f"C {item.carb_g:g}g")
            if item.fat_g is not None:
                macro_bits.append(f"F {item.fat_g:g}g")
            suffix = f" ({', '.join(macro_bits)})" if macro_bits else ""
            lines.append(f"  - {item.food}{suffix}")
        if meal.note:
            lines.append(f"  {meal.note}")

    lines.append("")
    lines.append(
        f"Approximate totals: {totals['protein_g']:g}g protein, {totals['carb_g']:g}g carbs, "
        f"{totals['fat_g']:g}g fat, {totals['calories']:g} cal"
    )
    lines.append(
        f"Daily target: {targets.cal_target:g} cal, {targets.protein_g:g}g protein, "
        f"{targets.carb_g:g}g carbs, {targets.fat_g:g}g fat"
    )

    if content.supplements:
        lines.append("")
        lines.append("Supplements & Bloodwork Insights:")
        for supp in content.supplements:
            lines.append(f"  - {supp.name}: {supp.frequency}")

    if content.health_advisory:
        lines.append("")
        medical = client_info.get("medical_condition")
        prefix = f"{medical}: " if medical else ""
        lines.append(f"Health note: {prefix}{content.health_advisory}")

    lines.append("")
    lines.append("Nutrition Guidelines:")
    for g in nutrition_guidelines(client_info.get("goal")):
        lines.append(f"  - {g}")

    lines.append("")
    lines.append("Food Substitute Guide:")
    for category, options in substitute_guide(client_info.get("diet_type")).items():
        lines.append(f"  {category}: {options}")

    cp = checkpoints(client_info.get("goal"), targets.cal_target)
    if cp:
        lines.append("")
        lines.append(f"Check points: {cp}")

    return "\n".join(lines)
