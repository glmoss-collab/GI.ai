"""Blanket (roll) and board pricing. All dollar figures come from a rates dict.

The two paths share geometry (SQFT) and diverge only on money:

* BLANKET (legacy CALC1) — rolls of 300 SQFT, adhesive-tier roll price plus
  a per-roll-hour travel adder from Athens.
* BOARD (legacy calc2) — flat $/SQFT.

Accessories are priced from the same rates file. CALC1 "Drains" and "Cassettes"
are flagged ``unverified`` in the example file — do not treat those as settled.
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from enum import Enum
from typing import Any, Mapping


class Adhesive(str, Enum):
    FSK_TAPE = "fsk_tape"
    WIRE_BANDING = "wire_banding"
    MASTIC = "mastic"


@dataclass(frozen=True)
class RollResult:
    rolls: int
    price_per_roll: float
    cost: float
    waste_sqft: float
    billed_sqft: float
    adhesive: Adhesive
    travel_hours_from_athens: float


@dataclass(frozen=True)
class BoardResult:
    sqft: float
    rate_per_sqft: float
    cost: float


@dataclass(frozen=True)
class AccessoryLine:
    kind: str
    quantity: float
    unit: str
    rate: float
    cost: float
    unverified: bool = False


def _require_rates(rates: Mapping[str, Any]) -> Mapping[str, Any]:
    if not rates:
        raise ValueError("rates mapping is required — never hardcode prices")
    return rates


def price_blanket(
    sqft: float,
    adhesive: Adhesive | str,
    *,
    travel_hours_from_athens: float = 0.0,
    rates: Mapping[str, Any],
) -> RollResult:
    """Price concealed duct wrap. ``sqft`` is already-derived wrap area."""
    rates = _require_rates(rates)
    if sqft < 0:
        raise ValueError("sqft must be >= 0")
    if travel_hours_from_athens < 0:
        raise ValueError("travel_hours_from_athens must be >= 0")

    adhesive_key = Adhesive(adhesive)
    roll_sqft = float(rates["roll_sqft"])
    if roll_sqft <= 0:
        raise ValueError("roll_sqft must be > 0")

    try:
        base = float(rates["adhesive"][adhesive_key.value])
    except KeyError as exc:
        raise KeyError(f"unknown adhesive: {adhesive_key.value}") from exc

    travel = float(rates["travel_per_roll_hour"]) * travel_hours_from_athens
    price_per_roll = base + travel

    rolls = 0 if sqft == 0 else math.ceil(sqft / roll_sqft)
    billed = rolls * roll_sqft
    waste = billed - sqft
    cost = round(rolls * price_per_roll, 2)
    return RollResult(
        rolls=rolls,
        price_per_roll=price_per_roll,
        cost=cost,
        waste_sqft=round(waste, 4),
        billed_sqft=billed,
        adhesive=adhesive_key,
        travel_hours_from_athens=travel_hours_from_athens,
    )


def price_board(sqft: float, *, rates: Mapping[str, Any]) -> BoardResult:
    rates = _require_rates(rates)
    if sqft < 0:
        raise ValueError("sqft must be >= 0")
    rate = float(rates["board_per_sqft"])
    return BoardResult(sqft=sqft, rate_per_sqft=rate, cost=round(sqft * rate, 2))


def price_accessories(
    counts: Mapping[str, float],
    *,
    rates: Mapping[str, Any],
) -> list[AccessoryLine]:
    """Price accessory counts. Unknown kinds fail loud (no silent skip)."""
    rates = _require_rates(rates)
    catalog = rates["accessories"]
    lines: list[AccessoryLine] = []
    for kind, quantity in counts.items():
        if quantity < 0:
            raise ValueError(f"accessory {kind} quantity must be >= 0")
        if kind not in catalog:
            raise KeyError(f"unknown accessory: {kind}")
        spec = catalog[kind]
        qty = float(quantity)
        unit = spec["unit"]
        if kind == "condensate_drain" and spec.get("lf_per_unit") and unit == "lf":
            # counts are unit counts; billed quantity is 30 LF per unit when set.
            qty = float(quantity) * float(spec["lf_per_unit"])
        rate = float(spec["rate"])
        lines.append(
            AccessoryLine(
                kind=kind,
                quantity=qty,
                unit=unit,
                rate=rate,
                cost=round(qty * rate, 2),
                unverified=bool(spec.get("unverified", False)),
            )
        )
    return lines
