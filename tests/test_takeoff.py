"""Takeoff aggregation — CALC1 rows 13–14 as code."""

import pytest

from giai_core.config import load_rates
from giai_core.geometry import DEFAULT_ALLOWANCE_IN, sqft
from giai_core.pricing import Adhesive
from giai_core.takeoff import Takeoff, TakeoffItem, lf_by_calc1_column, takeoff_from_items

RATES = load_rates()


def test_item_sqft_is_derived_not_stored():
    item = TakeoffItem.from_tag("10x10", 100)
    assert not hasattr(item, "sqft") or callable(getattr(item, "sqft"))
    assert item.sqft() == 425.0
    assert item.sqft(allowance_in=0) == pytest.approx(100 * 40 / 12)  # wrap only, no allowance


def test_empty_takeoff_totals_zero():
    s = Takeoff().summary()
    assert s.total_sqft_blanket == 0
    assert s.total_sqft_board == 0
    assert s.buckets == ()


def test_buckets_group_same_column():
    t = Takeoff()
    t.add_tag("10x10", 40)
    t.add_tag("12x8", 60)  # also W+H=20
    buckets = t.buckets()
    assert len(buckets) == 1
    assert buckets[0].column_in == 20
    assert buckets[0].linear_feet == 100
    assert buckets[0].sqft == pytest.approx(425.0)
    assert buckets[0].item_count == 2


def test_rect_and_round_are_separate_buckets():
    t = Takeoff()
    t.add_tag("10x10", 100)
    t.add_tag('14" RD', 50)
    s = t.summary()
    assert s.rect_sqft_blanket == pytest.approx(425.0)
    assert s.round_sqft_blanket == pytest.approx(sqft('14" RD', 50))
    assert s.total_sqft_blanket == pytest.approx(s.rect_sqft_blanket + s.round_sqft_blanket)
    assert len(s.buckets) == 2


def test_blanket_and_board_do_not_mix():
    t = Takeoff()
    t.add_tag("24x12", 80, material_path="blanket")
    t.add_tag("24x12", 80, material_path="board")
    s = t.summary()
    assert s.total_sqft_blanket == s.total_sqft_board
    assert s.total_sqft_blanket == pytest.approx(sqft("24x12", 80))
    paths = {b.material_path for b in s.buckets}
    assert paths == {"blanket", "board"}


def test_to_dict_round_trips_totals():
    t = Takeoff()
    t.add_tag("10x10", 100)
    t.add_tag('12" RD', 40)
    t.accessories["diffuser"] = 6
    payload = t.to_dict()
    assert payload["blanket"]["total_sqft"] == round(t.summary().total_sqft_blanket, 4)
    assert payload["accessories"]["diffuser"] == 6
    assert len(payload["items"]) == 2
    assert payload["allowance_in"] == DEFAULT_ALLOWANCE_IN


def test_lf_by_calc1_column_matches_row_13():
    t = Takeoff()
    t.add_tag("10x10", 25)
    t.add_tag("12x12", 10)  # column 24
    t.add_tag('14" RD', 99)  # not rect
    t.add_tag("24x12", 5, material_path="board")  # not blanket
    totals = lf_by_calc1_column(t)
    assert totals[20] == 25
    assert totals[24] == 10
    assert totals[36] == 0
    assert sum(totals.values()) == 35


def test_round_trip_items_buckets_price_blanket():
    """items → buckets → totals → price_blanket matches a hand-computed job."""
    t = Takeoff()
    t.add_tag("10x10", 100)          # 425.0
    t.add_tag('14" RD', 50)          # 50 * (pi*14+11)/12
    t.add_tag("24x12", 80, material_path="board")  # board, ignored by blanket

    hand_sqft = sqft("10x10", 100) + sqft('14" RD', 50)
    assert t.summary().total_sqft_blanket == pytest.approx(hand_sqft)

    priced = t.price_blanket(Adhesive.FSK_TAPE, travel_hours_from_athens=1, rates=RATES)
    rolls = 0 if hand_sqft == 0 else __import__("math").ceil(hand_sqft / RATES["roll_sqft"])
    per_roll = RATES["adhesive"]["fsk_tape"] + RATES["travel_per_roll_hour"] * 1
    assert priced.rolls == rolls
    assert priced.price_per_roll == per_roll
    assert priced.cost == pytest.approx(rolls * per_roll)


def test_price_board_uses_board_sqft_only():
    t = Takeoff()
    t.add_tag("10x10", 100)  # blanket
    t.add_tag("20x20", 50, material_path="board")
    board = t.price_board(rates=RATES)
    assert board.sqft == pytest.approx(sqft("20x20", 50))
    assert board.cost == pytest.approx(sqft("20x20", 50) * RATES["board_per_sqft"])


def test_takeoff_from_items():
    items = [
        TakeoffItem.from_tag("10x10", 10),
        TakeoffItem.from_tag("10x10", 15),
    ]
    t = takeoff_from_items(items)
    assert t.summary().total_sqft_blanket == pytest.approx(sqft("10x10", 25))


def test_unknown_material_path_fails_on_summary():
    item = TakeoffItem.from_tag("10x10", 10)
    item.material_path = "spray"  # type: ignore[assignment]
    t = Takeoff(items=[item])
    with pytest.raises(ValueError, match="material_path"):
        t.summary()


def test_accessories_pass_through_summary():
    t = Takeoff(accessories={"diffuser": 4, "drain": 2})
    assert t.summary().accessory_counts["diffuser"] == 4
    lines = t.price_accessories(rates=RATES)
    assert {ln.kind for ln in lines} == {"diffuser", "drain"}
