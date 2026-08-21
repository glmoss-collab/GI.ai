"""Duct insulation surface-area geometry.

SQFT is always derived from size + length + wrap allowance, never stored as an
input. Changing the allowance and re-reading a takeoff must reprice cleanly.

    rectangular:  sqft_per_lf = (2 * (width_in + height_in) + allowance_in) / 12
    round:        sqft_per_lf = (pi * diameter_in + allowance_in) / 12

``DEFAULT_ALLOWANCE_IN`` is the 11" wrap called out by the XL Duct Calc
(``=SUM(size*2, 11) * (1/12)``). ``LEGACY_ALLOWANCE_IN`` is the ~10.2" implied
by the hand-typed CALC1 / calc2 SQFT/LF tables. Those tables also disagree with
each other (size 20 is 4.20 on CALC1 and 4.18 on calc2) and round round-duct
factors to the nearest half foot.
"""

from __future__ import annotations

import math
import re
from dataclasses import dataclass
from typing import Literal, Sequence

DEFAULT_ALLOWANCE_IN = 11.0
LEGACY_ALLOWANCE_IN = 10.2

# CALC1 row 2, columns B–AB: rectangular buckets labeled by W+H (inches).
RECT_COLUMNS_CALC1: tuple[int, ...] = tuple(range(20, 74, 2))
# calc2 extends the same row with 74", 78", plus XL 80" / 144".
RECT_COLUMNS_CALC2: tuple[int, ...] = RECT_COLUMNS_CALC1 + (74, 78, 80, 144)
# CALC1 AF1:AL1 — round diameters. "<8"" buckets to 8.
ROUND_COLUMNS_CALC1: tuple[int, ...] = (8, 10, 12, 14, 16, 18, 22)
ROUND_COLUMNS_CALC2: tuple[int, ...] = (8, 10, 12, 14, 16)

Shape = Literal["RECT", "ROUND"]


_RECT_RE = re.compile(
    r"""
    ^\s*
    (?P<w>\d+(?:\.\d+)?)
    \s*["']?\s*
    [xX×]
    \s*
    (?P<h>\d+(?:\.\d+)?)
    \s*["']?
    (?:\s+(?P<rest>.+))?
    \s*$
    """,
    re.VERBOSE,
)

_ROUND_RE = re.compile(
    r"""
    ^\s*
    (?P<d>\d+(?:\.\d+)?)
    \s*["']?\s*
    (?:RD|RND|ROUND)\b
    (?:\s+(?P<rest>.+))?
    \s*$
    """,
    re.VERBOSE | re.IGNORECASE,
)

# "14\" OA RD", "12 RD SA" — RD token not necessarily glued to the number.
_ROUND_LOOSE_RE = re.compile(
    r"""
    ^\s*
    (?P<d>\d+(?:\.\d+)?)
    \s*["']?
    \s+
    (?P<rest>.*\b(?:RD|RND|ROUND)\b.*)$
    """,
    re.VERBOSE | re.IGNORECASE,
)


@dataclass(frozen=True)
class DuctSize:
    """Parsed duct geometry. Exactly one of (width+height) or diameter is set."""

    shape: Shape
    width_in: float | None = None
    height_in: float | None = None
    diameter_in: float | None = None
    system_type: str | None = None
    raw_tag: str = ""

    def __post_init__(self) -> None:
        if self.shape == "RECT":
            if self.width_in is None or self.height_in is None:
                raise ValueError("RECT size requires width_in and height_in")
            if self.width_in <= 0 or self.height_in <= 0:
                raise ValueError("RECT dimensions must be positive")
        elif self.shape == "ROUND":
            if self.diameter_in is None:
                raise ValueError("ROUND size requires diameter_in")
            if self.diameter_in <= 0:
                raise ValueError("ROUND diameter must be positive")
        else:
            raise ValueError(f"unknown shape: {self.shape}")

    @property
    def perimeter_in(self) -> float:
        if self.shape == "RECT":
            assert self.width_in is not None and self.height_in is not None
            return 2.0 * (self.width_in + self.height_in)
        assert self.diameter_in is not None
        return math.pi * self.diameter_in

    @property
    def combined_in(self) -> float:
        """W+H for rect, diameter for round — the CALC1 column key before snap."""
        if self.shape == "RECT":
            assert self.width_in is not None and self.height_in is not None
            return self.width_in + self.height_in
        assert self.diameter_in is not None
        return self.diameter_in

    def label(self) -> str:
        if self.shape == "RECT":
            w = _fmt_in(self.width_in or 0)
            h = _fmt_in(self.height_in or 0)
            return f"{w}x{h}"
        return f'{_fmt_in(self.diameter_in or 0)}" RD'


def parse_tag(tag: str) -> DuctSize:
    """Parse a shop-drawing size tag into a ``DuctSize``.

    Accepted forms (system suffix optional):

    * Rectangular: ``10x10``, ``10 x 12``, ``24"x12"``, ``14x12 return``
    * Round: ``14" RD``, ``14RD``, ``12 RND OA``, ``16" ROUND``, ``10 RD SA``
    """
    if not tag or not str(tag).strip():
        raise ValueError("empty duct tag")
    raw = str(tag).strip()

    m = _RECT_RE.match(raw)
    if m:
        rest = (m.group("rest") or "").strip() or None
        return DuctSize(
            shape="RECT",
            width_in=float(m.group("w")),
            height_in=float(m.group("h")),
            system_type=_system_from_rest(rest),
            raw_tag=raw,
        )

    m = _ROUND_RE.match(raw) or _ROUND_LOOSE_RE.match(raw)
    if m:
        rest = (m.group("rest") or "").strip() or None
        return DuctSize(
            shape="ROUND",
            diameter_in=float(m.group("d")),
            system_type=_system_from_rest(rest),
            raw_tag=raw,
        )

    raise ValueError(f"unrecognized duct tag: {tag!r}")


def sqft_per_lf(
    size: DuctSize | str,
    *,
    allowance_in: float = DEFAULT_ALLOWANCE_IN,
) -> float:
    """Square feet of wrap per linear foot of duct."""
    duct = size if isinstance(size, DuctSize) else parse_tag(size)
    if allowance_in < 0:
        raise ValueError("allowance_in must be >= 0")
    return (duct.perimeter_in + allowance_in) / 12.0


def sqft(
    size: DuctSize | str,
    linear_feet: float,
    *,
    allowance_in: float = DEFAULT_ALLOWANCE_IN,
    waste_multiplier: float = 0.0,
) -> float:
    """Total wrap SQFT for a run. ``waste_multiplier`` is extra (0.05 = 5%).

    The engine default is waste=0: waste lives in the unit price / roll rounding,
    matching RULES.md ('Waste is in the unit price, not the quantity').
    """
    if linear_feet < 0:
        raise ValueError("linear_feet must be >= 0")
    if waste_multiplier < 0:
        raise ValueError("waste_multiplier must be >= 0")
    return sqft_per_lf(size, allowance_in=allowance_in) * linear_feet * (
        1.0 + waste_multiplier
    )


def nearest_column(value: float, columns: Sequence[int]) -> int:
    """Snap ``value`` to the nearest column in ``columns`` (ties → smaller)."""
    if not columns:
        raise ValueError("columns must be non-empty")
    return min(columns, key=lambda c: (abs(c - value), c))


def rect_column(
    size: DuctSize | str,
    columns: Sequence[int] = RECT_COLUMNS_CALC1,
) -> int:
    duct = size if isinstance(size, DuctSize) else parse_tag(size)
    if duct.shape != "RECT":
        raise ValueError("rect_column requires a RECT size")
    return nearest_column(duct.combined_in, columns)


def round_column(
    size: DuctSize | str,
    columns: Sequence[int] = ROUND_COLUMNS_CALC1,
) -> int:
    duct = size if isinstance(size, DuctSize) else parse_tag(size)
    if duct.shape != "ROUND":
        raise ValueError("round_column requires a ROUND size")
    return nearest_column(duct.combined_in, columns)


def legacy_round_half_foot(value: float) -> float:
    """Round-duct SQFT/LF as CALC1 stored it: nearest half foot."""
    return round(value * 2.0) / 2.0


def _system_from_rest(rest: str | None) -> str | None:
    if not rest:
        return None
    cleaned = re.sub(r"\b(?:RD|RND|ROUND)\b", "", rest, flags=re.IGNORECASE)
    cleaned = cleaned.strip(" -/,")
    return cleaned.lower() or None


def _fmt_in(value: float) -> str:
    if float(value).is_integer():
        return str(int(value))
    return f"{value:g}"
