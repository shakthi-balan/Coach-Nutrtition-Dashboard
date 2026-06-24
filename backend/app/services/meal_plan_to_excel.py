"""
meal_plan_to_excel.py
Usage: python meal_plan_to_excel.py <input.txt> [output.xlsx]

Converts a structured meal plan .txt file (Priyanka/NutriCoach format)
into a formatted Excel file matching the Ankita PDF layout style.
"""

import sys
import re
from openpyxl import Workbook
from openpyxl.styles import (
    Font, PatternFill, Alignment, Border, Side, GradientFill
)
from openpyxl.utils import get_column_letter

# ── Colour palette ──────────────────────────────────────────────────────────
DARK_GREEN   = "1A3C2E"   # header background
MID_GREEN    = "2D6A4F"   # section headers
LIGHT_GREEN  = "D8F3DC"   # alternating row tint
ACCENT_GREEN = "52B788"   # sub-headers / borders
WHITE        = "FFFFFF"
NEAR_WHITE   = "F0FAF3"
GOLD         = "F4A261"   # macro highlight
SOFT_ORANGE  = "FFF3E0"   # macro row background

# ── Helpers ──────────────────────────────────────────────────────────────────
def thin_border(color="AAAAAA"):
    s = Side(style="thin", color=color)
    return Border(left=s, right=s, top=s, bottom=s)

def thick_border():
    s = Side(style="medium", color=DARK_GREEN)
    return Border(left=s, right=s, top=s, bottom=s)

def fill(hex_color):
    return PatternFill("solid", fgColor=hex_color)

def hdr_font(size=11, bold=True, color=WHITE):
    return Font(name="Arial", size=size, bold=bold, color=color)

def body_font(size=10, bold=False, color="1A1A1A"):
    return Font(name="Arial", size=size, bold=bold, color=color)

def write_cell(ws, row, col, value, font=None, fill_=None,
               align=None, border=None, wrap=False):
    c = ws.cell(row=row, column=col, value=value)
    if font:   c.font      = font
    if fill_:  c.fill      = fill_
    if align:  c.alignment = align
    if border: c.border    = border
    c.alignment = Alignment(
        horizontal=align or "left",
        vertical="center",
        wrap_text=wrap
    )
    return c

# ── Parser ───────────────────────────────────────────────────────────────────
def parse_txt_content(raw: str) -> dict:
    data = {
        "client_name": "",
        "note": "",
        "weeks": [],           # list of {week_label, meals: [{label, options}]}
        "macros": [],          # list of {metric, target, estimated}
        "key_notes": [],
    }

    # Client name from heading
    m = re.search(r"#\s+(.*?)'s Weekly Meal Plan", raw)
    if m:
        data["client_name"] = m.group(1).strip()

    # Advisory note (blockquote)
    m = re.search(r">\s*⚠️\s*\*\*Note:\*\*\s*(.+?)(?=\n\n|---)", raw, re.S)
    if m:
        data["note"] = re.sub(r"\s+", " ", m.group(1)).strip()

    # Weeks
    week_blocks = re.split(r"(?=##\s+Week\s+\d+)", raw)
    for block in week_blocks:
        wm = re.match(r"##\s+(Week\s+\d+)", block)
        if not wm:
            continue
        week_label = wm.group(1)
        meals = []
        meal_pattern = re.compile(
            r"-\s+\*\*(Breakfast|Lunch|Evening Snack|Dinner):\*\*\s*(.+?)(?=\n-\s+\*\*(?:Breakfast|Lunch|Evening Snack|Dinner)|\n---|\Z)",
            re.S
        )
        for mm in meal_pattern.finditer(block):
            label = mm.group(1)
            content = mm.group(2).strip()
            # Remove trailing markdown sections that leaked in
            content = re.split(r"\n\n---", content)[0].strip()
            # Remove residual bold markers
            content = re.sub(r"\*\*", "", content)
            # Split on | OR |
            options = [o.strip() for o in re.split(r"\|?\s*OR\s*\|?", content) if o.strip()]
            meals.append({"label": label, "options": options})
        data["weeks"].append({"week_label": week_label, "meals": meals})

    # Macros table
    macro_pattern = re.compile(
        r"\|\s*([^|]+?)\s*\|\s*([^|]+?)\s*\|\s*([^|]+?)\s*\|"
    )
    in_macro = False
    for line in raw.splitlines():
        if "Metric" in line and "Target" in line:
            in_macro = True
            continue
        if in_macro and line.startswith("|") and "---" not in line:
            parts = [p.strip() for p in line.strip("|").split("|")]
            if len(parts) == 3 and parts[0] not in ("Metric",):
                data["macros"].append({
                    "metric": parts[0],
                    "target": parts[1],
                    "estimated": parts[2]
                })

    # Key notes
    notes_m = re.search(r"##.*?Key Notes.*?\n(.*?)(?=\n##|\Z)", raw, re.S)
    if notes_m:
        for line in notes_m.group(1).splitlines():
            line = line.strip()
            # remove markdown bold/bullet
            line = re.sub(r"\*\*(.*?)\*\*", r"\1", line)
            line = re.sub(r"^[-•]\s*", "", line)
            if line:
                data["key_notes"].append(line)

    return data


def parse_txt(path):
    with open(path, encoding="utf-8") as f:
        return parse_txt_content(f.read())

# ── Excel builder ─────────────────────────────────────────────────────────────
def build_excel_bytes(data) -> bytes:
    from io import BytesIO

    buf = BytesIO()
    _write_workbook(data, buf)
    return buf.getvalue()


def build_excel(data, out_path):
    _write_workbook(data, out_path)
    print(f"✅  Saved → {out_path}")


def _write_workbook(data, destination):
    wb = Workbook()
    ws = wb.active
    ws.title = "Meal Plan"

    # Column widths
    col_widths = [22, 55, 55]
    for i, w in enumerate(col_widths, 1):
        ws.column_dimensions[get_column_letter(i)].width = w

    row = 1

    # ── MAIN TITLE ──────────────────────────────────────────────────────────
    ws.merge_cells(start_row=row, start_column=1, end_row=row, end_column=3)
    title_text = f"{data['client_name']}'s Weekly Meal Plan" if data["client_name"] else "Weekly Meal Plan"
    write_cell(ws, row, 1, title_text,
               font=Font(name="Arial", size=16, bold=True, color=WHITE),
               fill_=fill(DARK_GREEN),
               align="center")
    ws.row_dimensions[row].height = 32
    row += 1

    # ── ADVISORY NOTE ────────────────────────────────────────────────────────
    if data["note"]:
        ws.merge_cells(start_row=row, start_column=1, end_row=row, end_column=3)
        note_text = "⚠  " + re.sub(r"\*\*(.*?)\*\*", r"\1", data["note"])
        c = write_cell(ws, row, 1, note_text,
                       font=Font(name="Arial", size=9, italic=True, color="7B3F00"),
                       fill_=fill("FFF8E1"),
                       align="left", wrap=True)
        ws.row_dimensions[row].height = 40
        row += 1

    row += 1  # spacer

    # ── MACRO TABLE ──────────────────────────────────────────────────────────
    if data["macros"]:
        ws.merge_cells(start_row=row, start_column=1, end_row=row, end_column=3)
        write_cell(ws, row, 1, "📊  Daily Macros",
                   font=hdr_font(12),
                   fill_=fill(MID_GREEN),
                   align="center")
        ws.row_dimensions[row].height = 22
        row += 1

        # header row
        for col_i, hdr in enumerate(["Metric", "Target", "Estimated"], 1):
            write_cell(ws, row, col_i, hdr,
                       font=hdr_font(10),
                       fill_=fill(ACCENT_GREEN),
                       align="center",
                       border=thin_border())
        ws.row_dimensions[row].height = 18
        row += 1

        for i, mac in enumerate(data["macros"]):
            bg = SOFT_ORANGE if i % 2 == 0 else WHITE
            for col_i, val in enumerate([mac["metric"], mac["target"], mac["estimated"]], 1):
                write_cell(ws, row, col_i, val,
                           font=body_font(10, bold=(col_i == 1)),
                           fill_=fill(bg),
                           align="center",
                           border=thin_border())
            ws.row_dimensions[row].height = 16
            row += 1

        row += 1

    # ── MEAL WEEKS ───────────────────────────────────────────────────────────
    MEAL_COLORS = {
        "Breakfast":     ("E8F5E9", "1B5E20"),
        "Lunch":         ("E3F2FD", "0D47A1"),
        "Evening Snack": ("FFF9C4", "F57F17"),
        "Dinner":        ("FCE4EC", "880E4F"),
    }

    for week in data["weeks"]:
        # Week header
        ws.merge_cells(start_row=row, start_column=1, end_row=row, end_column=3)
        write_cell(ws, row, 1, f"🗓  {week['week_label']}",
                   font=hdr_font(13),
                   fill_=fill(DARK_GREEN),
                   align="center")
        ws.row_dimensions[row].height = 26
        row += 1

        # Column sub-headers
        for col_i, hdr in enumerate(["Meal", "Option A", "Option B"], 1):
            write_cell(ws, row, col_i, hdr,
                       font=hdr_font(10),
                       fill_=fill(ACCENT_GREEN),
                       align="center",
                       border=thin_border())
        ws.row_dimensions[row].height = 18
        row += 1

        for meal in week["meals"]:
            label = meal["label"]
            options = meal["options"]
            bg_light, bg_text = MEAL_COLORS.get(label, (LIGHT_GREEN, DARK_GREEN))

            opt_a = options[0] if len(options) > 0 else ""
            opt_b = options[1] if len(options) > 1 else ""

            # Estimate row height based on text length
            max_len = max(len(opt_a), len(opt_b), 1)
            row_h = max(30, min(80, (max_len // 45 + 1) * 18))

            write_cell(ws, row, 1, label,
                       font=Font(name="Arial", size=10, bold=True, color=bg_text),
                       fill_=fill(bg_light),
                       align="center",
                       border=thin_border())
            ws.row_dimensions[row].height = row_h

            for col_i, text in [(2, opt_a), (3, opt_b)]:
                write_cell(ws, row, col_i, text,
                           font=body_font(9),
                           fill_=fill(NEAR_WHITE if col_i == 2 else WHITE),
                           align="left",
                           border=thin_border(),
                           wrap=True)
            row += 1

        row += 1  # gap between weeks

    # ── KEY NOTES ────────────────────────────────────────────────────────────
    if data["key_notes"]:
        ws.merge_cells(start_row=row, start_column=1, end_row=row, end_column=3)
        write_cell(ws, row, 1, "💡  Key Notes",
                   font=hdr_font(12),
                   fill_=fill(MID_GREEN),
                   align="center")
        ws.row_dimensions[row].height = 22
        row += 1

        for i, note in enumerate(data["key_notes"]):
            bg = LIGHT_GREEN if i % 2 == 0 else WHITE
            ws.merge_cells(start_row=row, start_column=1, end_row=row, end_column=3)
            # Extract bold prefix if present (e.g. "Rotate alternatives:")
            m = re.match(r"^([^:—–]+[:—–])\s*(.*)", note)
            if m:
                prefix, rest = m.group(1), m.group(2)
                cell_val = f"• {prefix} {rest}"
            else:
                cell_val = f"• {note}"

            write_cell(ws, row, 1, cell_val,
                       font=body_font(9),
                       fill_=fill(bg),
                       align="left",
                       border=thin_border(),
                       wrap=True)
            ws.row_dimensions[row].height = max(18, min(50, len(cell_val) // 6 * 5))
            row += 1

    # ── FOOTER ───────────────────────────────────────────────────────────────
    row += 1
    ws.merge_cells(start_row=row, start_column=1, end_row=row, end_column=3)
    write_cell(ws, row, 1,
               "All quantities are uncooked portions unless stated. Use a food weighing scale. Track on HealthifyMe / MyFitnessPal / Cronometer.",
               font=Font(name="Arial", size=8, italic=True, color="666666"),
               fill_=fill("F5F5F5"),
               align="center", wrap=True)
    ws.row_dimensions[row].height = 20

    # Freeze top row
    ws.freeze_panes = "A2"

    wb.save(destination)


# ── Entry point ───────────────────────────────────────────────────────────────
if __name__ == "__main__":
    if len(sys.argv) < 2:
        print("Usage: python meal_plan_to_excel.py <input.txt> [output.xlsx]")
        sys.exit(1)

    in_path  = sys.argv[1]
    out_path = sys.argv[2] if len(sys.argv) > 2 else in_path.replace(".txt", ".xlsx")

    data = parse_txt(in_path)
    build_excel(data, out_path)
