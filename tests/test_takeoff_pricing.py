"""Blanket / board / accessory pricing against SYNTHETIC rates only."""

import math

import pytest

from giai_core.config import load_rates
from giai_core.pricing import Adhesive, price_accessories, price_blanket, price_board

RATES = load_rates()


def test_example_rates_are_marked_synthetic():
    assert "SYNTHETIC" in RATES["version"] or "SYNTHETIC" in RATES.get("note", "")


def test_blanket_9810_sqft_is_33_rolls_90_waste():
    result = price_blanket(9810, Adhesive.FSK_TAPE, rates=RATES)
    assert result.rolls == 33
    assert result.waste_sqft == pytest.approx(90.0)
    assert result.billed_sqft == 9900


def test_blanket_adds_travel_per_roll_hour():
    no_travel = price_blanket(9810, Adhesive.FSK_TAPE, rates=RATES)
    with_travel = price_blanket(
        9810, Adhesive.FSK_TAPE, travel_hours_from_athens=1, rates=RATES
    )
    assert with_travel.price_per_roll == no_travel.price_per_roll + RATES["travel_per_roll_hour"]
    assert with_travel.cost == pytest.approx(33 * with_travel.price_per_roll)


def test_blanket_zero_sqft_is_zero_rolls():
    result = price_blanket(0, Adhesive.FSK_TAPE, rates=RATES)
    assert result.rolls == 0
    assert result.cost == 0
    assert result.waste_sqft == 0


def test_blanket_exact_roll_has_no_waste():
    result = price_blanket(600, Adhesive.MASTIC, rates=RATES)
    assert result.rolls == 2
    assert result.waste_sqft == 0


def test_blanket_unknown_adhesive_fails_loud():
    with pytest.raises(ValueError):
        price_blanket(100, "duct_tape", rates=RATES)


def test_blanket_requires_rates():
    with pytest.raises(ValueError, match="rates"):
        price_blanket(100, Adhesive.FSK_TAPE, rates={})


def test_blanket_rejects_negative_sqft():
    with pytest.raises(ValueError):
        price_blanket(-1, Adhesive.FSK_TAPE, rates=RATES)


def test_wire_banding_uses_its_base():
    fsk = price_blanket(300, Adhesive.FSK_TAPE, rates=RATES)
    wire = price_blanket(300, Adhesive.WIRE_BANDING, rates=RATES)
    assert wire.price_per_roll == RATES["adhesive"]["wire_banding"]
    assert wire.cost > fsk.cost


def test_board_is_flat_sqft():
    result = price_board(100, rates=RATES)
    assert result.rate_per_sqft == RATES["board_per_sqft"]
    assert result.cost == pytest.approx(100 * RATES["board_per_sqft"])


def test_board_rejects_negative():
    with pytest.raises(ValueError):
        price_board(-0.1, rates=RATES)


def test_accessories_diffuser_and_outdoor():
    lines = price_accessories({"diffuser": 4, "outdoor_unit_ajac": 2}, rates=RATES)
    by_kind = {ln.kind: ln for ln in lines}
    assert by_kind["diffuser"].cost == pytest.approx(4 * RATES["accessories"]["diffuser"]["rate"])
    assert by_kind["outdoor_unit_ajac"].cost == pytest.approx(
        2 * RATES["accessories"]["outdoor_unit_ajac"]["rate"]
    )
    assert by_kind["diffuser"].unverified is False


def test_condensate_drain_expands_lf_per_unit():
    lines = price_accessories({"condensate_drain": 2}, rates=RATES)
    spec = RATES["accessories"]["condensate_drain"]
    assert lines[0].quantity == 2 * spec["lf_per_unit"]
    assert lines[0].cost == pytest.approx(lines[0].quantity * spec["rate"])


def test_unverified_accessories_flagged():
    lines = price_accessories({"drain": 3, "cassette": 1}, rates=RATES)
    assert all(ln.unverified for ln in lines)


def test_unknown_accessory_fails_loud():
    with pytest.raises(KeyError, match="unknown accessory"):
        price_accessories({"widget": 1}, rates=RATES)


def test_ceil_partial_roll():
    # 301 sqft → 2 rolls
    assert price_blanket(301, Adhesive.FSK_TAPE, rates=RATES).rolls == 2
    assert math.ceil(301 / 300) == 2
