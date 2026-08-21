"""Geometry: tag parsing, SQFT/LF, CALC1 column snap."""

import math

import pytest

from giai_core.geometry import (
    DEFAULT_ALLOWANCE_IN,
    LEGACY_ALLOWANCE_IN,
    DuctSize,
    legacy_round_half_foot,
    nearest_column,
    parse_tag,
    rect_column,
    round_column,
    sqft,
    sqft_per_lf,
)


def test_default_allowance_is_eleven():
    assert DEFAULT_ALLOWANCE_IN == 11.0


def test_legacy_allowance_is_ten_point_two():
    assert LEGACY_ALLOWANCE_IN == 10.2


def test_sqft_10x10_100lf_is_425():
    # (2*(10+10)+11)/12 * 100 = 4.25 * 100
    assert sqft("10x10", 100) == 425.0


def test_sqft_accepts_ductsize():
    size = DuctSize(shape="RECT", width_in=10, height_in=10)
    assert sqft(size, 100) == 425.0


def test_rect_sqft_per_lf_matches_xl_duct_calc():
    # XL Duct Calc: =SUM(size*2, 11)*(1/12) for a square of 'size'
    # For W+H = 88 (e.g. 44x44): (2*88+11)/12 = 15.5833...
    assert sqft_per_lf("44x44") == pytest.approx(15.5833333333)


def test_rect_sqft_per_lf_24x12():
    # W+H=36 → (72+11)/12 = 6.9166...
    assert sqft_per_lf("24x12") == pytest.approx(83 / 12)


def test_round_sqft_per_lf_uses_pi():
    expected = (math.pi * 14 + 11) / 12
    assert sqft_per_lf('14" RD') == pytest.approx(expected)


def test_round_22_engine_vs_legacy_half_foot():
    engine = sqft_per_lf('22" RD')
    legacy = legacy_round_half_foot(sqft_per_lf('22" RD', allowance_in=LEGACY_ALLOWANCE_IN))
    # Build plan: half-foot rounding under-measures 22" round by ~2.7%.
    assert engine == pytest.approx((math.pi * 22 + 11) / 12)
    assert legacy == 6.5
    rel = (engine - 6.5) / engine
    assert 0.02 < rel < 0.04


def test_waste_multiplier_scales():
    assert sqft("10x10", 100, waste_multiplier=0.05) == pytest.approx(446.25)


def test_zero_length_is_zero_sqft():
    assert sqft("10x10", 0) == 0.0


@pytest.mark.parametrize(
    "tag,shape,w,h,d,system",
    [
        ("10x10", "RECT", 10, 10, None, None),
        ("10 x 12", "RECT", 10, 12, None, None),
        ('24"x12"', "RECT", 24, 12, None, None),
        ("14x12 return", "RECT", 14, 12, None, "return"),
        ("10x10 supply", "RECT", 10, 10, None, "supply"),
        ("24x12 RA", "RECT", 24, 12, None, "ra"),
        ('14" RD', "ROUND", None, None, 14, None),
        ("14RD", "ROUND", None, None, 14, None),
        ("12 RND OA", "ROUND", None, None, 12, "oa"),
        ('16" ROUND', "ROUND", None, None, 16, None),
        ("10 RD SA", "ROUND", None, None, 10, "sa"),
        ('14" OA RD', "ROUND", None, None, 14, "oa"),
        ("8.5x11", "RECT", 8.5, 11, None, None),
    ],
)
def test_parse_tag(tag, shape, w, h, d, system):
    size = parse_tag(tag)
    assert size.shape == shape
    assert size.width_in == w
    assert size.height_in == h
    assert size.diameter_in == d
    assert size.system_type == system


def test_parse_tag_rejects_empty():
    with pytest.raises(ValueError, match="empty"):
        parse_tag("  ")


def test_parse_tag_rejects_garbage():
    with pytest.raises(ValueError, match="unrecognized"):
        parse_tag("duct")


def test_parse_tag_rejects_zero_rect():
    with pytest.raises(ValueError):
        DuctSize(shape="RECT", width_in=0, height_in=10)


def test_parse_tag_rejects_zero_round():
    with pytest.raises(ValueError):
        DuctSize(shape="ROUND", diameter_in=0)


def test_negative_lf_rejected():
    with pytest.raises(ValueError):
        sqft("10x10", -1)


def test_negative_allowance_rejected():
    with pytest.raises(ValueError):
        sqft_per_lf("10x10", allowance_in=-1)


def test_rect_column_10x10_is_20():
    assert rect_column("10x10") == 20


def test_rect_column_24x12_is_36():
    assert rect_column("24x12") == 36


def test_rect_column_20x16_is_36():
    assert rect_column("20x16") == 36


def test_round_column_14_is_14():
    assert round_column('14" RD') == 14


def test_round_column_under_8_buckets_to_8():
    assert round_column('6" RD') == 8


def test_round_column_20_snaps_to_nearest():
    # |20-18|=2, |20-22|=2 → smaller column wins
    assert round_column('20" RD') == 18


def test_nearest_column_tie_prefers_smaller():
    assert nearest_column(21, (20, 22)) == 20


def test_nearest_column_empty_raises():
    with pytest.raises(ValueError):
        nearest_column(10, ())


def test_label_rect_and_round():
    assert parse_tag("10x10").label() == "10x10"
    assert parse_tag('14" RD').label() == '14" RD'


def test_legacy_allowance_moves_sqft_per_lf_by_zero_point_zero_six_seven():
    delta = sqft_per_lf("10x10") - sqft_per_lf("10x10", allowance_in=LEGACY_ALLOWANCE_IN)
    assert delta == pytest.approx((11.0 - 10.2) / 12.0)


def test_first_difference_of_formula_is_one_third_per_two_inches():
    a = sqft_per_lf("10x10")  # combined 20
    b = sqft_per_lf("12x10")  # combined 22
    assert b - a == pytest.approx(1 / 3)  # 2" of W+H → 4" of perimeter / 12
