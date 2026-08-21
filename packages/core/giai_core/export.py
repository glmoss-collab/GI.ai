"""Write a CALC1 / calc2 / Job_Config workbook from a Takeoff.

The output is a clean structured workbook with the same sheets and the same
SQFT math as the engine (not a pixel-perfect clone of the hand-built .xlsx).
Dollar figures come from the rates dict passed in — never from this module.
"""

from __future__ import annotations

from datetime import date
from typing import Any, Mapping

from openpyxl import Workbook
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter
from openpyxl.worksheet.worksheet import Worksheet

from .geometry import (
    DEFAULT_ALLOWANCE_IN,
    RECT_COLUMNS_CALC1,
    RECT_COLUMNS_CALC2,
    ROUND_COLUMNS_CALC1,
    ROUND_COLUMNS_CALC2,
    DuctSize,
    sqft_per_lf,
)
from .pricing import Adhesive, price_accessories, price_blanket, price_board
from .takeoff import Takeoff

_HEADER_FILL = PatternFill("solid", fgColor="1F4E79")
_HEADER_FONT = Font(color="FFFFFF", bold=True)
_SECTION_FILL = PatternFill("solid", fgColor="D6DCE4")
_INPUT_FILL = PatternFill("solid", fgColor="FFF2CC")


def export_workbook(
    takeoff: Takeoff,
    *,
    rates: Mapping[str, Any],
    adhesive: Adhesive | str = Adhesive.FSK_TAPE,
    travel_hours_from_athens: float = 0.0,
    path: str | None = None,
) -> Workbook:
    wb = Workbook()
    _write_job_config(
        wb.active,
        takeoff,
        rates=rates,
        adhesive=Adhesive(adhesive),
        travel_hours=travel_hours_from_athens,
    )
    _write_size_sheet(
        wb.create_sheet("CALC1"),
        takeoff,
        material_path="blanket",
        rect_columns=RECT_COLUMNS_CALC1,
        round_columns=ROUND_COLUMNS_CALC1,
        title="CALC1 — Blanket (concealed wrap)",
        rates=rates,
    )
    _write_size_sheet(
        wb.create_sheet("calc2"),
        takeoff,
        material_path="board",
        rect_columns=RECT_COLUMNS_CALC2,
        round_columns=ROUND_COLUMNS_CALC2,
        title="calc2 — Board (exposed)",
        rates=rates,
    )
    _write_priced_summary(
        wb.create_sheet("Priced_Summary"),
        takeoff,
        rates=rates,
        adhesive=Adhesive(adhesive),
        travel_hours=travel_hours_from_athens,
    )
    if path:
        wb.save(path)
    return wb


def _write_job_config(
    ws: Worksheet,
    takeoff: Takeoff,
    *,
    rates: Mapping[str, Any],
    adhesive: Adhesive,
    travel_hours: float,
) -> None:
    ws.title = "Job_Config"
    ws["A1"] = "DUCT TAKE OFF CALCULATOR"
    ws["A1"].font = Font(bold=True, size=16)
    ws["A3"] = "JOB INFORMATION"
    ws["A3"].fill = _SECTION_FILL
    ws["A3"].font = Font(bold=True)

    job = takeoff.job
    fields = [
        ("Job Name:", job.get("name", "")),
        ("Job Location:", job.get("location", "")),
        ("Contractor:", job.get("contractor", "")),
        ("Estimator:", job.get("estimator", "")),
        ("Date:", job.get("date", date.today().isoformat())),
        ("Adhesive:", adhesive.value),
        ("Travel hours from Athens:", travel_hours),
        ("Wrap allowance (in):", takeoff.allowance_in),
        ("Rates file version:", rates.get("version", "")),
    ]
    for i, (label, value) in enumerate(fields, start=4):
        ws.cell(i, 1, label)
        cell = ws.cell(i, 2, value)
        cell.fill = _INPUT_FILL

    ws["A14"] = "ROLL PRICING CONFIGURATION"
    ws["A14"].fill = _SECTION_FILL
    ws["A14"].font = Font(bold=True)
    ws["A15"] = "Values below are copied from the loaded rates file (never hardcoded)."
    ws["A17"] = "Adhesive Type"
    ws["B17"] = "Base Price/Roll"
    ws["A17"].font = Font(bold=True)
    ws["B17"].font = Font(bold=True)
    for row, (key, price) in enumerate(rates["adhesive"].items(), start=18):
        ws.cell(row, 1, key)
        ws.cell(row, 2, float(price))

    ws["A22"] = "Board $/SQFT"
    ws["B22"] = float(rates["board_per_sqft"])
    ws["A23"] = "Roll SQFT"
    ws["B23"] = float(rates["roll_sqft"])
    ws["A24"] = "Travel $/roll/hour"
    ws["B24"] = float(rates["travel_per_roll_hour"])

    ws.column_dimensions["A"].width = 36
    ws.column_dimensions["B"].width = 22


def _write_size_sheet(
    ws: Worksheet,
    takeoff: Takeoff,
    *,
    material_path: str,
    rect_columns: tuple[int, ...],
    round_columns: tuple[int, ...],
    title: str,
    rates: Mapping[str, Any],
) -> None:
    ws["A1"] = title
    ws["A1"].font = Font(bold=True, size=14)

    # Row 3 = SQFT/LF, row 4 = Size", row 5 = LF Total, row 6 = SQFT
    ws["A3"] = "SQFT/LF"
    ws["A4"] = 'Size"'
    ws["A5"] = "LF Total:"
    ws["A6"] = "SQFT:"

    lf_by_col: dict[int, float] = {c: 0.0 for c in rect_columns}
    sqft_by_col: dict[int, float] = {c: 0.0 for c in rect_columns}
    for item in takeoff.items:
        if item.material_path != material_path or item.size.shape != "RECT":
            continue
        col = item.column()
        if col not in lf_by_col:
            continue
        lf_by_col[col] += item.length_feet
        sqft_by_col[col] += item.sqft(takeoff.allowance_in)

    for i, size in enumerate(rect_columns):
        col = i + 2
        dummy = DuctSize(shape="RECT", width_in=size / 2, height_in=size / 2)
        factor = sqft_per_lf(dummy, allowance_in=takeoff.allowance_in)
        header = ws.cell(2, col, "RECT")
        header.fill = _HEADER_FILL
        header.font = _HEADER_FONT
        ws.cell(3, col, round(factor, 4))
        ws.cell(4, col, size)
        ws.cell(5, col, round(lf_by_col[size], 3))
        ws.cell(6, col, round(sqft_by_col[size], 3))
        ws.column_dimensions[get_column_letter(col)].width = 8

    # Round block starts after a gap column.
    round_start = len(rect_columns) + 4
    ws.cell(2, round_start, "ROUND").fill = _HEADER_FILL
    ws.cell(2, round_start).font = _HEADER_FONT
    ws.cell(3, round_start, "SQFT/LF")
    ws.cell(4, round_start, 'Size"')
    ws.cell(5, round_start, "LF Total:")
    ws.cell(6, round_start, "SQFT:")

    r_lf = {c: 0.0 for c in round_columns}
    r_sq = {c: 0.0 for c in round_columns}
    for item in takeoff.items:
        if item.material_path != material_path or item.size.shape != "ROUND":
            continue
        col = item.column()
        if col not in r_lf:
            continue
        r_lf[col] += item.length_feet
        r_sq[col] += item.sqft(takeoff.allowance_in)

    for i, size in enumerate(round_columns):
        col = round_start + 1 + i
        dummy = DuctSize(shape="ROUND", diameter_in=float(size))
        factor = sqft_per_lf(dummy, allowance_in=takeoff.allowance_in)
        ws.cell(3, col, round(factor, 4))
        ws.cell(4, col, size if size > 8 else "<8\"")
        ws.cell(5, col, round(r_lf[size], 3))
        ws.cell(6, col, round(r_sq[size], 3))
        ws.column_dimensions[get_column_letter(col)].width = 8

    rect_total = sum(sqft_by_col.values())
    round_total = sum(r_sq.values())
    ws["A8"] = "SUMMARY"
    ws["A8"].fill = _SECTION_FILL
    ws["A8"].font = Font(bold=True)
    ws["A9"] = "Rectangular Duct SQFT:"
    ws["B9"] = round(rect_total, 3)
    ws["A10"] = "Round Duct SQFT:"
    ws["B10"] = round(round_total, 3)
    ws["A11"] = "TOTAL SQFT:"
    ws["B11"] = round(rect_total + round_total, 3)
    ws["B11"].font = Font(bold=True)

    if material_path == "blanket":
        ws["A13"] = "Accessories (counts)"
        ws["A13"].font = Font(bold=True)
        ws["A14"] = "Drains (unverified unit)"
        ws["B14"] = takeoff.accessories.get("drain", 0)
        ws["A15"] = "Diffusers"
        ws["B15"] = takeoff.accessories.get("diffuser", 0)
        ws["A16"] = "Grease wrap SQFT"
        ws["B16"] = takeoff.accessories.get("grease_wrap", 0)
        ws["A17"] = "Cassettes (unverified unit)"
        ws["B17"] = takeoff.accessories.get("cassette", 0)
    else:
        ws["A13"] = "Accessories (counts)"
        ws["A13"].font = Font(bold=True)
        ws["A14"] = "Units + condensate (30 LF/unit)"
        ws["B14"] = takeoff.accessories.get("condensate_drain", 0)
        ws["A15"] = "Outdoor AJAC"
        ws["B15"] = takeoff.accessories.get("outdoor_unit_ajac", 0)
        ws["A16"] = "Grease wrap SQFT"
        ws["B16"] = takeoff.accessories.get("grease_wrap", 0)

    ws.column_dimensions["A"].width = 36
    ws["A3"].alignment = Alignment(horizontal="right")
    ws["A4"].alignment = Alignment(horizontal="right")
    ws["A5"].alignment = Alignment(horizontal="right")
    ws["A6"].alignment = Alignment(horizontal="right")


def _write_priced_summary(
    ws: Worksheet,
    takeoff: Takeoff,
    *,
    rates: Mapping[str, Any],
    adhesive: Adhesive,
    travel_hours: float,
) -> None:
    summary = takeoff.summary()
    blanket = price_blanket(
        summary.total_sqft_blanket,
        adhesive,
        travel_hours_from_athens=travel_hours,
        rates=rates,
    )
    board = price_board(summary.total_sqft_board, rates=rates)
    extras = price_accessories(takeoff.accessories, rates=rates)

    ws["A1"] = "PRICED SUMMARY"
    ws["A1"].font = Font(bold=True, size=16)
    ws["A2"] = f"Rates version: {rates.get('version', '')}"
    ws["A3"] = f"Allowance: {takeoff.allowance_in} in  (engine default {DEFAULT_ALLOWANCE_IN})"

    rows = [
        ("Blanket SQFT", round(summary.total_sqft_blanket, 3)),
        ("Blanket rolls", blanket.rolls),
        ("Price / roll", blanket.price_per_roll),
        ("Blanket cost", blanket.cost),
        ("Waste SQFT", round(blanket.waste_sqft, 3)),
        ("Board SQFT", round(summary.total_sqft_board, 3)),
        ("Board $/SQFT", board.rate_per_sqft),
        ("Board cost", board.cost),
    ]
    for i, (label, value) in enumerate(rows, start=5):
        ws.cell(i, 1, label)
        ws.cell(i, 2, value)

    ws["A15"] = "Accessories"
    ws["A15"].font = Font(bold=True)
    ws["A16"] = "Kind"
    ws["B16"] = "Qty"
    ws["C16"] = "Unit"
    ws["D16"] = "Rate"
    ws["E16"] = "Cost"
    ws["F16"] = "Unverified"
    extra_cost = 0.0
    for i, line in enumerate(extras, start=17):
        ws.cell(i, 1, line.kind)
        ws.cell(i, 2, line.quantity)
        ws.cell(i, 3, line.unit)
        ws.cell(i, 4, line.rate)
        ws.cell(i, 5, line.cost)
        ws.cell(i, 6, line.unverified)
        extra_cost += line.cost

    total = round(blanket.cost + board.cost + extra_cost, 2)
    total_row = 18 + max(len(extras), 1)
    ws.cell(total_row, 1, "JOB TOTAL (materials, no OH&P)")
    ws.cell(total_row, 5, total)
    ws.cell(total_row, 1).font = Font(bold=True)
    ws.cell(total_row, 5).font = Font(bold=True)
    ws.column_dimensions["A"].width = 40
    ws.column_dimensions["B"].width = 14
