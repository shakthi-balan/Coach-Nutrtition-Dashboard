"""
meal_plan_to_excel.py

Builds an .xlsx workbook for a generated nutrition plan, mirroring the coach's
reference template (see /sampledata): a 5-column Meals/Protein/Carb/Fat/
Calories table with one row per food item, a Supplements table, a Nutrition
Guidelines block, a Food Substitute Guide, and a Check points row.

Reads directly from the structured `plan_data` dict produced by the LLM
service (app.services.llm) plus the deterministic sections from
app.services.plan_render — no regex re-parsing of freeform text, so nothing
the model generated is ever dropped on export.

CLI usage: python meal_plan_to_excel.py <input.json> [output.xlsx]
  input.json: {"client_name", "diet_type", "goal", "medical_condition",
               "cal_target", "protein_g", "carb_g", "fat_g",
               "meals", "supplements", "health_advisory"}
"""

import json
import sys

from openpyxl import Workbook
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter

from app.services.plan_render import (
    INTRO_SECTIONS,
    checkpoints,
    nutrition_guidelines,
    substitute_guide,
)

# ── Colour palette (matches the reference coach template) ──────────────────
BLUE       = "9DC3E6"   # table headers / totals rows / substitute-guide title
GREEN      = "B7D7A8"   # section/category label rows
WHITE      = "FFFFFF"
LIGHT_GRAY = "F2F2F2"   # note rows (e.g. "Example: Spinach, Broccoli...")

_NUM_COLS = 5  # Meal | Protein | Carb | Fat | Calories


def thin_border():
    s = Side(style="thin", color="AAAAAA")
    return Border(left=s, right=s, top=s, bottom=s)


def fill(hex_color):
    return PatternFill("solid", fgColor=hex_color)


def write_cell(ws, row, col, value, *, bold=False, italic=False, size=10,
               fill_=None, align="left", wrap=False, border=True):
    c = ws.cell(row=row, column=col, value=value)
    c.font = Font(name="Arial", size=size, bold=bold, italic=italic, color="1A1A1A")
    if fill_:
        c.fill = fill(fill_)
    if border:
        c.border = thin_border()
    c.alignment = Alignment(horizontal=align, vertical="center", wrap_text=wrap)
    return c


def merged_row(ws, row, value, *, bold=False, italic=False, size=10,
               fill_=None, align="left", wrap=False, end_col=_NUM_COLS, border=True):
    ws.merge_cells(start_row=row, start_column=1, end_row=row, end_column=end_col)
    return write_cell(ws, row, 1, value, bold=bold, italic=italic, size=size,
                       fill_=fill_, align=align, wrap=wrap, border=border)


def _fmt(n):
    if n is None:
        return ""
    return int(n) if float(n).is_integer() else round(float(n), 1)


# ── Section writers ──────────────────────────────────────────────────────────

def _write_meals_table(ws, row: int, plan_data: dict) -> int:
    totals = plan_data.get("totals", {})
    for col_i, hdr in enumerate(["Meals:", "Protein", "Carb", "Fat", "Calories"], 1):
        write_cell(ws, row, col_i, hdr, bold=True, fill_=BLUE, align="left" if col_i == 1 else "center")
    row += 1

    for label, text in INTRO_SECTIONS:
        merged_row(ws, row, label, bold=True, fill_=GREEN)
        row += 1
        merged_row(ws, row, text, fill_=WHITE)
        row += 1

    for meal in plan_data.get("meals", []):
        label = meal["label"]
        merged_row(ws, row, f"{label} :" if not label.rstrip().endswith(":") else label,
                   bold=True, fill_=GREEN)
        row += 1

        for item in meal.get("items", []):
            write_cell(ws, row, 1, item["food"], fill_=WHITE, wrap=True)
            for col_i, key in [(2, "protein_g"), (3, "carb_g"), (4, "fat_g"), (5, "calories")]:
                write_cell(ws, row, col_i, _fmt(item.get(key)), fill_=WHITE, align="right")
            row += 1

        if meal.get("note"):
            merged_row(ws, row, meal["note"], italic=True, fill_=LIGHT_GRAY)
            row += 1

    merged_row(ws, row, "Flexible Calories:", bold=True, fill_=GREEN)
    row += 1

    write_cell(ws, row, 1, "Approximate Values:", bold=True, fill_=BLUE)
    for col_i, key in [(2, "protein_g"), (3, "carb_g"), (4, "fat_g"), (5, "calories")]:
        suffix = "cal" if key == "calories" else "g"
        val = totals.get(key)
        write_cell(ws, row, col_i, f"{_fmt(val)}{suffix}" if val is not None else "",
                   bold=True, fill_=BLUE, align="center")
    row += 1

    return row + 1  # gap


def _write_supplements_table(ws, row: int, plan_data: dict, medical_condition, health_advisory) -> int:
    supplements = plan_data.get("supplements", [])
    if not supplements and not health_advisory:
        return row

    write_cell(ws, row, 1, "Supplements & Bloodwork Insights", bold=True, fill_=GREEN, align="center")
    ws.merge_cells(start_row=row, start_column=2, end_row=row, end_column=_NUM_COLS)
    write_cell(ws, row, 2, "Frequency", bold=True, fill_=GREEN, align="center")
    row += 1

    for supp in supplements:
        write_cell(ws, row, 1, supp["name"], fill_=WHITE, wrap=True)
        ws.merge_cells(start_row=row, start_column=2, end_row=row, end_column=_NUM_COLS)
        write_cell(ws, row, 2, supp.get("frequency", ""), fill_=WHITE, wrap=True)
        row += 1

    if health_advisory:
        write_cell(ws, row, 1, medical_condition or "Health note", fill_=WHITE, wrap=True)
        ws.merge_cells(start_row=row, start_column=2, end_row=row, end_column=_NUM_COLS)
        write_cell(ws, row, 2, health_advisory, fill_=WHITE, wrap=True)
        row += 1

    return row + 1  # gap


def _write_guidelines(ws, row: int, goal) -> int:
    merged_row(ws, row, "Nutrition Guidelines :", bold=True, fill_=GREEN)
    row += 1
    text = "\n".join(f"- {g}" for g in nutrition_guidelines(goal))
    merged_row(ws, row, text, fill_=WHITE, wrap=True)
    ws.row_dimensions[row].height = 15 * len(nutrition_guidelines(goal))
    row += 1
    return row + 1  # gap


def _write_substitute_guide(ws, row: int, diet_type) -> int:
    merged_row(ws, row, "Food Substitute Guide", bold=True, fill_=BLUE, align="center")
    row += 1
    for category, options in substitute_guide(diet_type).items():
        merged_row(ws, row, f"{category}:", bold=True, fill_=GREEN)
        row += 1
        merged_row(ws, row, options, fill_=WHITE, wrap=True)
        row += 1
    return row + 1  # gap


def _write_checkpoints(ws, row: int, goal, cal_target) -> int:
    merged_row(ws, row, "Check points:", bold=True, fill_=GREEN)
    row += 1
    merged_row(ws, row, checkpoints(goal, cal_target), fill_=WHITE)
    row += 1
    return row


# ── Workbook builder ─────────────────────────────────────────────────────────

def build_excel_bytes(plan_data: dict, client_info: dict, targets: dict) -> bytes:
    from io import BytesIO

    buf = BytesIO()
    _write_workbook(plan_data, client_info, targets, buf)
    return buf.getvalue()


def build_excel(plan_data: dict, client_info: dict, targets: dict, out_path: str) -> None:
    _write_workbook(plan_data, client_info, targets, out_path)
    print(f"✅  Saved → {out_path}")


def _write_workbook(plan_data: dict, client_info: dict, targets: dict, destination) -> None:
    wb = Workbook()
    ws = wb.active
    ws.title = "Meal Plan"

    for i, w in enumerate([46, 12, 12, 12, 14], 1):
        ws.column_dimensions[get_column_letter(i)].width = w

    row = 1
    client_name = client_info.get("client_name")
    if client_name:
        merged_row(ws, row, f"{client_name}'s Nutrition Plan", bold=True, size=14,
                   fill_=BLUE, align="center", border=False)
        ws.row_dimensions[row].height = 26
        row += 2

    row = _write_meals_table(ws, row, plan_data)
    row = _write_supplements_table(
        ws, row, plan_data,
        client_info.get("medical_condition"),
        plan_data.get("health_advisory"),
    )
    row = _write_guidelines(ws, row, client_info.get("goal"))
    row = _write_substitute_guide(ws, row, client_info.get("diet_type"))
    row = _write_checkpoints(ws, row, client_info.get("goal"), targets.get("calories") or 0)

    ws.freeze_panes = "A2"
    wb.save(destination)


# ── Entry point ───────────────────────────────────────────────────────────────
if __name__ == "__main__":
    if len(sys.argv) < 2:
        print("Usage: python meal_plan_to_excel.py <input.json> [output.xlsx]")
        sys.exit(1)

    in_path = sys.argv[1]
    out_path = sys.argv[2] if len(sys.argv) > 2 else in_path.replace(".json", ".xlsx")

    with open(in_path, encoding="utf-8") as f:
        raw = json.load(f)

    plan_data = {
        "meals": raw.get("meals", []),
        "supplements": raw.get("supplements", []),
        "health_advisory": raw.get("health_advisory"),
    }
    client_info = {
        "client_name": raw.get("client_name"),
        "diet_type": raw.get("diet_type"),
        "goal": raw.get("goal"),
        "medical_condition": raw.get("medical_condition"),
    }
    targets = {
        "calories": raw.get("cal_target"),
        "protein_g": raw.get("protein_g"),
        "carb_g": raw.get("carb_g"),
        "fat_g": raw.get("fat_g"),
    }
    build_excel(plan_data, client_info, targets, out_path)
