"""PDF proposal renderer — smoke test: a valid, non-trivial PDF is produced from a
priced quote. (Content layout is data-driven from the same estimate the XLSX and
engine tests already lock down.)"""

import json
from pathlib import Path

from app.engine.models import Takeoff
from app.engine.pricebook import Pricebook
from app.engine.pricing_engine import PricingEngine
from app.quote.assemble import assemble_quote
from app.quote.models import ProjectInfo
from app.quote.render_pdf import to_pdf

PB = Pricebook(json.loads(Path("pricebooks/example.pricebook.json").read_text()))


def test_pdf_is_valid_and_nontrivial():
    takeoff = Takeoff(project_id="PH1", mode="QUICK", items=[
        {"category": "duct_wrap", "spec_key": "fiberglass_1.5in", "quantity": 100, "unit": "sqft"},
        {"category": "duct_liner", "spec_key": "fiberglass_1.0in", "quantity": 50, "unit": "sqft"},
    ])
    est = PricingEngine(PB).price(takeoff)
    quote = assemble_quote(ProjectInfo(project_id="PH1", name="Maple Apartments", phase="PH1"), est)

    data = to_pdf(quote)
    assert data[:4] == b"%PDF"          # valid PDF header
    assert data[-5:].rstrip() == b"%%EOF" or b"%%EOF" in data[-1024:]
    assert len(data) > 1500             # has real content, not an empty doc
