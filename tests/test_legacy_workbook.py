"""Legacy CALC1 / calc2 SQFT/LF tables vs the engine.

The 61 hand-typed cells are one function of two variables. This module records
how far the engine (11" allowance, true π) sits from each cell so a future
allowance change shows up as a test failure rather than a silent bid shift.
"""

from __future__ import annotations

import math

import pytest

from giai_core.config import load_legacy_tables
from giai_core.geometry import (
    DEFAULT_ALLOWANCE_IN,
    LEGACY_ALLOWANCE_IN,
    DuctSize,
    legacy_round_half_foot,
    sqft_per_lf,
)

TABLES = load_legacy_tables()

# Engine (11") minus a ~10.2" table cell is 0.8/12 ≈ 0.067, plus hand-rounding.
RECT_DEPARTURE_TOL = 0.12
# 22" round is the worst cell: true π + 11" vs half-foot 6.5 ≈ 0.176.
ROUND_DEPARTURE_TOL = 0.20


def _rect_size(combined_in: int) -> DuctSize:
    half = combined_in / 2.0
    return DuctSize(shape="RECT", width_in=half, height_in=half)


def _round_size(diameter_in: int) -> DuctSize:
    return DuctSize(shape="ROUND", diameter_in=float(diameter_in))


@pytest.mark.parametrize(
    "size,legacy",
    list(zip(TABLES["calc1_rect"]["sizes"], TABLES["calc1_rect"]["sqft_per_lf"])),
)
def test_calc1_rect_departure_within_tolerance(size, legacy):
    engine = sqft_per_lf(_rect_size(size))
    assert abs(engine - legacy) <= RECT_DEPARTURE_TOL


@pytest.mark.parametrize(
    "size,legacy",
    list(zip(TABLES["calc2_rect"]["sizes"], TABLES["calc2_rect"]["sqft_per_lf"])),
)
def test_calc2_rect_departure_within_tolerance(size, legacy):
    engine = sqft_per_lf(_rect_size(size))
    assert abs(engine - legacy) <= RECT_DEPARTURE_TOL


@pytest.mark.parametrize(
    "size,legacy",
    list(zip(TABLES["calc1_round"]["sizes"], TABLES["calc1_round"]["sqft_per_lf"])),
)
def test_calc1_round_departure_within_tolerance(size, legacy):
    engine = sqft_per_lf(_round_size(size))
    assert abs(engine - legacy) <= ROUND_DEPARTURE_TOL


@pytest.mark.parametrize(
    "size,legacy",
    list(zip(TABLES["calc2_round"]["sizes"], TABLES["calc2_round"]["sqft_per_lf"])),
)
def test_calc2_round_departure_within_tolerance(size, legacy):
    engine = sqft_per_lf(_round_size(size))
    assert abs(engine - legacy) <= ROUND_DEPARTURE_TOL


def test_calc1_and_calc2_disagree_on_size_20():
    c1 = TABLES["calc1_rect"]["sqft_per_lf"][0]
    c2 = TABLES["calc2_rect"]["sqft_per_lf"][0]
    assert TABLES["calc1_rect"]["sizes"][0] == 20
    assert c1 == 4.2
    assert c2 == 4.18
    assert c1 != c2


def test_legacy_allowance_tracks_calc1_rect_size_20():
    engine_legacy = sqft_per_lf(_rect_size(20), allowance_in=LEGACY_ALLOWANCE_IN)
    # (40+10.2)/12 = 4.1833... — sits between the two hand-typed cells.
    assert engine_legacy == pytest.approx(4.183333, abs=1e-4)
    assert abs(engine_legacy - 4.20) < 0.02
    assert abs(engine_legacy - 4.18) < 0.01


def test_calc2_xl_80_and_144_use_eleven_inch_allowance():
    # calc2 80" = 14.25 and 144" = 24.91 are exactly the 11" formula.
    assert sqft_per_lf(_rect_size(80)) == pytest.approx(14.25)
    assert sqft_per_lf(_rect_size(144)) == pytest.approx(24.916666, abs=0.005)
    idx80 = TABLES["calc2_rect"]["sizes"].index(80)
    idx144 = TABLES["calc2_rect"]["sizes"].index(144)
    assert TABLES["calc2_rect"]["sqft_per_lf"][idx80] == 14.25
    assert TABLES["calc2_rect"]["sqft_per_lf"][idx144] == 24.91


def test_round_half_foot_reproduces_calc1_round_row():
    for size, legacy in zip(
        TABLES["calc1_round"]["sizes"], TABLES["calc1_round"]["sqft_per_lf"]
    ):
        factor = sqft_per_lf(_round_size(size), allowance_in=LEGACY_ALLOWANCE_IN)
        assert legacy_round_half_foot(factor) == pytest.approx(legacy)


def test_first_differences_are_one_third():
    """2\" of size → +1/3 SQFT/LF. The hand-typed row wobbles around this."""
    sizes = TABLES["calc1_rect"]["sizes"]
    vals = TABLES["calc1_rect"]["sqft_per_lf"]
    diffs = [round(vals[i + 1] - vals[i], 4) for i in range(len(vals) - 1)]
    assert all(abs(d - (1 / 3)) < 0.04 for d in diffs)
    assert sizes[1] - sizes[0] == 2


def test_engine_default_is_not_the_legacy_constant():
    assert DEFAULT_ALLOWANCE_IN != LEGACY_ALLOWANCE_IN


def test_legacy_table_counts():
    # 27 CALC1 rect + 31 calc2 rect (27+2+2 XL) + 7 CALC1 round + 5 calc2 round.
    # 27+31+7+5 = 70 transcribed cells; 61 of them are the "one function of two
    # variables" the build plan counted (27+27+7), calc2 extras are XL + short round.
    assert len(TABLES["calc1_rect"]["sqft_per_lf"]) == 27
    assert len(TABLES["calc1_round"]["sqft_per_lf"]) == 7
    assert len(TABLES["calc2_rect"]["sqft_per_lf"]) == 31
    assert len(TABLES["calc2_round"]["sqft_per_lf"]) == 5


def test_true_pi_not_half_foot_is_the_engine():
    engine = sqft_per_lf(_round_size(12))
    assert engine == pytest.approx((math.pi * 12 + 11) / 12)
    assert engine != 4.0  # 4.0 is the legacy half-foot cell
