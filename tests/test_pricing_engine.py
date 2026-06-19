import json
from pathlib import Path

import pytest

from app.engine.models import Takeoff
from app.engine.pricebook import Pricebook
from app.engine.pricing_engine import PricingEngine

PB = Pricebook(json.loads(Path("pricebooks/example.pricebook.json").read_text()))


def _takeoff():
    return Takeoff(project_id="P1", mode="QUICK", items=[
        {"category": "duct_wrap", "spec_key": "fiberglass_1.5in", "quantity": 100, "unit": "sqft"},
    ])


def test_known_total():
    est = PricingEngine(PB).price(_takeoff())
    # material 100*1.00=100 ; labor 100*0.02*50=100 ; subtotal 200 ; ohp 200*0.15=30.0
    assert est.subtotal == 200.0
    assert est.ohp == 30.0
    assert est.total == 230.0


def test_deterministic():
    a = PricingEngine(PB).price(_takeoff())
    b = PricingEngine(PB).price(_takeoff())
    assert a.model_dump() == b.model_dump()


def test_missing_spec_fails_loud():
    bad = Takeoff(project_id="P1", mode="QUICK", items=[
        {"category": "duct_wrap", "spec_key": "does_not_exist", "quantity": 1, "unit": "sqft"},
    ])
    with pytest.raises(KeyError):
        PricingEngine(PB).price(bad)
