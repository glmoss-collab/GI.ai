"""Pricebook structural validation — the gate every book passes through, including
any a customer uploads."""

import copy
import json
from pathlib import Path

import pytest

from app.engine.pricebook import Pricebook, PricebookError, validate_pricebook

EXAMPLE = json.loads(Path("pricebooks/example.pricebook.json").read_text())


def test_example_pricebook_is_valid():
    validate_pricebook(EXAMPLE)          # does not raise
    Pricebook(EXAMPLE)                   # constructs


def test_unit_rate_exposes_unit():
    pb = Pricebook(EXAMPLE)
    assert pb.unit_rate("pipe_insulation", "fiberglass_1.0in").unit == "lf"


@pytest.mark.parametrize("mutate", [
    lambda d: d.pop("contingency_rate"),                                  # missing top-level key
    lambda d: d.update(ohp_rate=-0.1),                                    # negative rate
    lambda d: d.update(ohp_rate=True),                                    # bool sneaking in as a number
    lambda d: d.update(version=""),                                       # empty version
    lambda d: d.update(rates={}),                                         # no rates
    lambda d: d["rates"]["duct_wrap"]["fiberglass_1.5in"].pop("unit"),    # rate missing unit
    lambda d: d["rates"]["duct_wrap"]["fiberglass_1.5in"].update(unit_price=-1),
])
def test_invalid_pricebook_rejected(mutate):
    bad = copy.deepcopy(EXAMPLE)
    mutate(bad)
    with pytest.raises(PricebookError):
        validate_pricebook(bad)
