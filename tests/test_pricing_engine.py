import json
from pathlib import Path

import pytest

from app.engine.models import Takeoff
from app.engine.pricebook import Pricebook
from app.engine.pricing_engine import PricingEngine

PB = Pricebook(json.loads(Path("pricebooks/example.pricebook.json").read_text()))


def _takeoff(**kw):
    return Takeoff(project_id="P1", mode="QUICK", items=[
        {"category": "duct_wrap", "spec_key": "fiberglass_1.5in", "quantity": 100, "unit": "sqft"},
    ], **kw)


def test_known_total():
    est = PricingEngine(PB).price(_takeoff())
    # material 100*1.00 = 100 ; outdoor 0 ; subtotal 100
    # contingency 100*0.10 = 10 ; ohp 100*0.15 = 15 ; total 125
    assert est.material_subtotal == 100.0
    assert est.subtotal == 100.0
    assert est.contingency == 10.0
    assert est.ohp == 15.0
    assert est.total == 125.0


def test_labor_is_derived_not_billed():
    # Labor is embedded in the all-in unit price — derived hours exist for crew
    # scheduling but never move the bid total (RULES.md §6).
    est = PricingEngine(PB).price(_takeoff())
    assert est.derived_labor_hours == 2.0          # 100 * 0.02
    assert est.total == est.subtotal + est.contingency + est.ohp


def test_outdoor_unit_adder_applied():
    est = PricingEngine(PB).price(_takeoff(outdoor_units=2))
    # outdoor 2*400 = 800 ; subtotal 100+800 = 900
    # contingency 90 ; ohp 135 ; total 1125
    assert est.outdoor_unit_total == 800.0
    assert est.subtotal == 900.0
    assert est.total == 1125.0


def test_out_of_scope_item_excluded_not_priced():
    t = Takeoff(project_id="P1", mode="QUICK", items=[
        {"category": "duct_wrap", "spec_key": "fiberglass_1.5in", "quantity": 100, "unit": "sqft"},
        {"category": "duct_liner", "spec_key": "fiberglass_1.0in", "quantity": 50, "unit": "sqft"},
    ])
    est = PricingEngine(PB).price(t)
    assert len(est.lines) == 1                      # liner not priced
    assert len(est.excluded) == 1
    assert est.excluded[0].category == "duct_liner"
    assert est.subtotal == 100.0                    # unchanged by the excluded item


def test_deterministic():
    a = PricingEngine(PB).price(_takeoff(outdoor_units=2))
    b = PricingEngine(PB).price(_takeoff(outdoor_units=2))
    assert a.model_dump() == b.model_dump()


def test_missing_spec_fails_loud():
    bad = Takeoff(project_id="P1", mode="QUICK", items=[
        {"category": "duct_wrap", "spec_key": "does_not_exist", "quantity": 1, "unit": "sqft"},
    ])
    with pytest.raises(KeyError):
        PricingEngine(PB).price(bad)


def test_material_summary_rolls_up_duplicate_specs():
    # Two duct runs of the same spec must read as ONE clear material line, so the
    # estimator sees "300 sqft of fiberglass_1.5in", not two scattered rows.
    t = Takeoff(project_id="PH1", mode="QUICK", items=[
        {"category": "duct_wrap", "spec_key": "fiberglass_1.5in", "quantity": 100, "unit": "sqft"},
        {"category": "duct_wrap", "spec_key": "fiberglass_1.5in", "quantity": 200, "unit": "sqft"},
        {"category": "pipe_insulation", "spec_key": "fiberglass_1.0in", "quantity": 40, "unit": "lf"},
    ])
    est = PricingEngine(PB).price(t)

    assert est.project_id == "PH1"
    assert len(est.lines) == 3                       # raw lines preserved
    summary = {(m.category, m.spec_key): m for m in est.material_summary}
    assert summary[("duct_wrap", "fiberglass_1.5in")].quantity == 300.0
    assert summary[("pipe_insulation", "fiberglass_1.0in")].quantity == 40.0
    # The rollup reconciles exactly with the priced subtotal.
    assert round(sum(m.extension for m in est.material_summary), 2) == est.material_subtotal


def test_unit_mismatch_fails_loud():
    # pipe_insulation/fiberglass_1.0in prices in lf; a takeoff calling it sqft is a
    # silent underbid unless the engine rejects it.
    bad = Takeoff(project_id="P1", mode="QUICK", items=[
        {"category": "pipe_insulation", "spec_key": "fiberglass_1.0in", "quantity": 10, "unit": "sqft"},
    ])
    with pytest.raises(ValueError, match="unit mismatch"):
        PricingEngine(PB).price(bad)
