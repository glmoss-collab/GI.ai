"""XLSX takeoff renderer — built from a real priced estimate, read back cell-wise."""

import json
from io import BytesIO
from pathlib import Path

from openpyxl import load_workbook

from app.engine.models import Takeoff
from app.engine.pricebook import Pricebook
from app.engine.pricing_engine import PricingEngine
from app.quote.assemble import assemble_quote
from app.quote.models import ProjectInfo
from app.quote.render_xlsx import to_xlsx

PB = Pricebook(json.loads(Path("pricebooks/example.pricebook.json").read_text()))


def _quote():
    takeoff = Takeoff(project_id="PH1", mode="QUICK", items=[
        {"category": "duct_wrap", "spec_key": "fiberglass_1.5in", "quantity": 100, "unit": "sqft"},
        {"category": "duct_wrap", "spec_key": "fiberglass_1.5in", "quantity": 200, "unit": "sqft"},
        {"category": "duct_liner", "spec_key": "fiberglass_1.0in", "quantity": 50, "unit": "sqft"},
    ])
    est = PricingEngine(PB).price(takeoff)
    project = ProjectInfo(project_id="PH1", name="Maple Apartments", location="Athens, GA",
                          phase="PH1", customer="Acme GC", date="2026-06-23")
    return assemble_quote(project, est), est


def _cells(ws):
    return [[c.value for c in row] for row in ws.iter_rows()]


def test_xlsx_has_project_header_and_rolled_up_materials():
    quote, est = _quote()
    wb = load_workbook(BytesIO(to_xlsx(quote)))
    rows = _cells(wb.active)
    flat = [v for row in rows for v in row]

    assert "Maple Apartments" in flat
    assert "PH1" in flat                                  # phase / bid scope shown
    # The two duct runs are one rolled-up 300 sqft line, not two.
    mat_rows = [r for r in rows if r[0] == "duct_wrap"]
    assert len(mat_rows) == 1
    assert mat_rows[0][2] == 300.0

    total_row = next(r for r in rows if r[0] == "TOTAL")
    assert total_row[5] == est.total


def test_xlsx_lists_exclusions():
    quote, _ = _quote()
    rows = _cells(load_workbook(BytesIO(to_xlsx(quote))).active)
    flat = [v for row in rows for v in row]
    assert any("EXCLUSIONS" in str(v) for v in flat)
    assert any(r[0] == "duct_liner" for r in rows)        # the excluded item is named
