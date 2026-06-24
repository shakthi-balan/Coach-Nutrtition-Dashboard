"""Deterministic macro calculator.

Given a client's weight, goal, and optional calorie override, returns the
calorie target and gram targets for protein, carbs, and fat.

The LLM receives these as fixed constraints; it only decides the meal names.
Keeping this pure-Python and unit-tested ensures the math is always correct
regardless of what the model generates.
"""

from dataclasses import dataclass
from typing import Optional


@dataclass
class MacroTargets:
    cal_target: float
    protein_g: float
    carb_g: float
    fat_g: float


def calculate_macros(
    weight_kg: float,
    goal: str,
    cal_override: Optional[float] = None,
    protein_override: Optional[float] = None,
    carb_override: Optional[float] = None,
    fat_override: Optional[float] = None,
) -> MacroTargets:
    """Compute daily macro targets.

    Calorie base (when no override):
      fat loss / cut / lean → 30 kcal/kg
      muscle gain / bulk    → 40 kcal/kg
      anything else         → 35 kcal/kg (maintenance)

    Protein: 2.0 g/kg. Fat: 25% of total calories. Carbs: remainder.

    Each of cal/protein/carb/fat can be overridden independently (the coach
    dashboard lets a coach hand-edit any macro before generating a plan) —
    overridden fields are taken as-is; the rest are still derived from the
    formula above.
    """
    goal_lower = (goal or "").lower()

    if cal_override:
        cal_target = float(cal_override)
    elif any(kw in goal_lower for kw in ("loss", "cut", "lean")):
        cal_target = weight_kg * 30
    elif any(kw in goal_lower for kw in ("muscle", "gain", "bulk")):
        cal_target = weight_kg * 40
    else:
        cal_target = weight_kg * 35

    protein_g = float(protein_override) if protein_override else weight_kg * 2.0
    fat_g = float(fat_override) if fat_override else (cal_target * 0.25) / 9
    carb_g = float(carb_override) if carb_override else (
        cal_target - (protein_g * 4) - (fat_g * 9)
    ) / 4

    return MacroTargets(
        cal_target=round(cal_target, 1),
        protein_g=round(protein_g, 1),
        carb_g=round(max(carb_g, 0), 1),
        fat_g=round(fat_g, 1),
    )
