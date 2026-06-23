"""Per-quote Adjustments — the estimator's price levers. Empty adjustments are a
no-op; each lever moves the total deterministically without touching the pricebook."""

import json
from pathlib import Path

from app.engine.models import Adjustments, Takeoff
from app.engine.pricebook import Pricebook
from app.engine.pricing_engine import PricingEngine

PB = Pricebook(json.loads(Path("pricebooks/example.pricebook.json").read_text()))


def _takeoff():
    return Takeoff(project_id="P1", mode="QUICK", items=[
        {"category": "duct_wrap", "spec_key": "fiberglass_1.5in", "quantity": 100, "unit": "sqft"},
    ])


def test_empty_adjustments_match_no_adjustments():
    a = PricingEngine(PB).price(_takeoff())
    b = PricingEngine(PB).price(_takeoff(), Adjustments())
    assert a.model_dump() == b.model_dump()


def test_unit_price_override_changes_total():
    # Default unit_price 1.00 -> 100 material. Override to 2.00 -> 200 material.
    adj = Adjustments(unit_price_overrides={"duct_wrap": {"fiberglass_1.5in": 2.00}})
    est = PricingEngine(PB).price(_takeoff(), adj)
    assert est.material_subtotal == 200.0
    assert est.lines[0].unit_price == 2.00
    # contingency 200*0.10=20, ohp 200*0.15=30, total 250
    assert est.total == 250.0


def test_travel_cost_flows_through_markups():
    adj = Adjustments(travel_cost=50.0)
    est = PricingEngine(PB).price(_takeoff(), adj)
    assert est.travel_cost == 50.0
    assert est.subtotal == 150.0                 # 100 material + 50 travel
    # contingency 15, ohp 22.5, total 187.5
    assert est.total == 187.5


def test_rate_overrides_apply():
    adj = Adjustments(ohp_rate=0.25, contingency_rate=0.0)
    est = PricingEngine(PB).price(_takeoff(), adj)
    assert est.contingency == 0.0
    assert est.ohp == 25.0                        # 100 * 0.25
    assert est.total == 125.0                     # 100 + 0 + 25
