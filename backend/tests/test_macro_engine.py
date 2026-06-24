"""Unit tests for the deterministic macro engine.

Same inputs must always produce the same outputs (no LLM involvement here).
"""

import pytest
from app.services.macro_engine import MacroTargets, calculate_macros


def test_fat_loss():
    result = calculate_macros(weight_kg=70, goal="fat loss")
    assert result.cal_target == 70 * 30
    assert result.protein_g == 70 * 2.0


def test_muscle_gain():
    result = calculate_macros(weight_kg=80, goal="muscle gain")
    assert result.cal_target == 80 * 40


def test_maintenance():
    result = calculate_macros(weight_kg=65, goal="maintenance")
    assert result.cal_target == 65 * 35


def test_cal_override():
    result = calculate_macros(weight_kg=70, goal="fat loss", cal_override=1800)
    assert result.cal_target == 1800.0


def test_macro_math_adds_up():
    r = calculate_macros(weight_kg=75, goal="maintenance")
    # Protein + fat + carb calories should roughly equal cal_target (allow rounding).
    total = r.protein_g * 4 + r.fat_g * 9 + r.carb_g * 4
    assert abs(total - r.cal_target) < 2


def test_carbs_never_negative():
    # Extreme: very high protein relative to calories still keeps carbs >= 0.
    result = calculate_macros(weight_kg=200, goal="fat loss")
    assert result.carb_g >= 0


def test_deterministic():
    a = calculate_macros(weight_kg=70, goal="fat loss")
    b = calculate_macros(weight_kg=70, goal="fat loss")
    assert a == b


def test_protein_override():
    result = calculate_macros(weight_kg=70, goal="fat loss", protein_override=180)
    assert result.protein_g == 180.0
    # Calories still derived normally — only protein was pinned.
    assert result.cal_target == 70 * 30


def test_carb_and_fat_override():
    result = calculate_macros(weight_kg=70, goal="maintenance", carb_override=200, fat_override=50)
    assert result.carb_g == 200.0
    assert result.fat_g == 50.0


def test_all_macros_overridden():
    result = calculate_macros(
        weight_kg=70, goal="maintenance",
        cal_override=2000, protein_override=150, carb_override=200, fat_override=60,
    )
    assert result.cal_target == 2000.0
    assert result.protein_g == 150.0
    assert result.carb_g == 200.0
    assert result.fat_g == 60.0
