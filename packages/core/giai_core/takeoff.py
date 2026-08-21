"""Takeoff items and CALC1 / calc2 bucket aggregation.

``sqft`` is derived on every read from size + linear_feet + allowance. Do not
persist SQFT as an input; changing the wrap allowance must reprice history.
"""

from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass, field
from typing import Any, Iterable, Literal, Mapping, Sequence
from uuid import uuid4

from .geometry import (
    DEFAULT_ALLOWANCE_IN,
    RECT_COLUMNS_CALC1,
    RECT_COLUMNS_CALC2,
    ROUND_COLUMNS_CALC1,
    ROUND_COLUMNS_CALC2,
    DuctSize,
    parse_tag,
    rect_column,
    round_column,
    sqft as geometry_sqft,
    sqft_per_lf,
)
from .pricing import (
    Adhesive,
    BoardResult,
    RollResult,
    price_accessories,
    price_blanket,
    price_board,
)

MaterialPath = Literal["blanket", "board"]
Shape = Literal["RECT", "ROUND"]


@dataclass
class TakeoffItem:
    """One traced (or typed) duct run. ``sqft`` is a derived property."""

    length_feet: float
    size: DuctSize
    material_path: MaterialPath = "blanket"
    location: str | None = None
    id: str = field(default_factory=lambda: uuid4().hex)
    points: list[tuple[float, float]] = field(default_factory=list)
    page_no: int | None = None

    @classmethod
    def from_tag(
        cls,
        tag: str,
        length_feet: float,
        *,
        material_path: MaterialPath = "blanket",
        **kwargs: Any,
    ) -> "TakeoffItem":
        return cls(
            length_feet=length_feet,
            size=parse_tag(tag),
            material_path=material_path,
            **kwargs,
        )

    def sqft(self, allowance_in: float = DEFAULT_ALLOWANCE_IN) -> float:
        if self.length_feet < 0:
            raise ValueError("length_feet must be >= 0")
        return geometry_sqft(self.size, self.length_feet, allowance_in=allowance_in)

    def column(self) -> int:
        if self.size.shape == "RECT":
            cols = (
                RECT_COLUMNS_CALC2
                if self.material_path == "board"
                else RECT_COLUMNS_CALC1
            )
            return rect_column(self.size, cols)
        cols = (
            ROUND_COLUMNS_CALC2
            if self.material_path == "board"
            else ROUND_COLUMNS_CALC1
        )
        return round_column(self.size, cols)


@dataclass(frozen=True)
class Bucket:
    material_path: MaterialPath
    shape: Shape
    column_in: int
    linear_feet: float
    sqft: float
    item_count: int
    sqft_per_lf: float


@dataclass(frozen=True)
class TakeoffSummary:
    """CALC1 rows 17–19 (and the calc2 board twin), plus per-size buckets."""

    rect_sqft_blanket: float
    round_sqft_blanket: float
    total_sqft_blanket: float
    rect_sqft_board: float
    round_sqft_board: float
    total_sqft_board: float
    buckets: tuple[Bucket, ...]
    accessory_counts: dict[str, float]
    allowance_in: float

    def to_dict(self) -> dict[str, Any]:
        return {
            "allowance_in": self.allowance_in,
            "blanket": {
                "rect_sqft": round(self.rect_sqft_blanket, 4),
                "round_sqft": round(self.round_sqft_blanket, 4),
                "total_sqft": round(self.total_sqft_blanket, 4),
            },
            "board": {
                "rect_sqft": round(self.rect_sqft_board, 4),
                "round_sqft": round(self.round_sqft_board, 4),
                "total_sqft": round(self.total_sqft_board, 4),
            },
            "buckets": [
                {
                    "material_path": b.material_path,
                    "shape": b.shape,
                    "column_in": b.column_in,
                    "linear_feet": round(b.linear_feet, 4),
                    "sqft": round(b.sqft, 4),
                    "item_count": b.item_count,
                    "sqft_per_lf": round(b.sqft_per_lf, 6),
                }
                for b in self.buckets
            ],
            "accessories": dict(self.accessory_counts),
        }


@dataclass
class Takeoff:
    items: list[TakeoffItem] = field(default_factory=list)
    accessories: dict[str, float] = field(default_factory=dict)
    allowance_in: float = DEFAULT_ALLOWANCE_IN
    job: dict[str, Any] = field(default_factory=dict)

    def add(self, item: TakeoffItem) -> TakeoffItem:
        self.items.append(item)
        return item

    def add_tag(
        self,
        tag: str,
        length_feet: float,
        *,
        material_path: MaterialPath = "blanket",
        **kwargs: Any,
    ) -> TakeoffItem:
        item = TakeoffItem.from_tag(
            tag, length_feet, material_path=material_path, **kwargs
        )
        return self.add(item)

    def buckets(self) -> list[Bucket]:
        groups: dict[tuple[str, str, int], list[TakeoffItem]] = defaultdict(list)
        for item in self.items:
            key = (item.material_path, item.size.shape, item.column())
            groups[key].append(item)

        out: list[Bucket] = []
        for (path, shape, column), members in sorted(
            groups.items(), key=lambda kv: (kv[0][0], kv[0][1], kv[0][2])
        ):
            lf = sum(m.length_feet for m in members)
            area = sum(m.sqft(self.allowance_in) for m in members)
            factor = area / lf if lf else 0.0
            out.append(
                Bucket(
                    material_path=path,  # type: ignore[arg-type]
                    shape=shape,  # type: ignore[arg-type]
                    column_in=column,
                    linear_feet=lf,
                    sqft=area,
                    item_count=len(members),
                    sqft_per_lf=factor,
                )
            )
        return out

    def summary(self) -> TakeoffSummary:
        rect_b = round_b = rect_d = round_d = 0.0
        for item in self.items:
            area = item.sqft(self.allowance_in)
            if item.material_path == "blanket":
                if item.size.shape == "RECT":
                    rect_b += area
                else:
                    round_b += area
            elif item.material_path == "board":
                if item.size.shape == "RECT":
                    rect_d += area
                else:
                    round_d += area
            else:
                raise ValueError(f"unknown material_path: {item.material_path}")
        return TakeoffSummary(
            rect_sqft_blanket=rect_b,
            round_sqft_blanket=round_b,
            total_sqft_blanket=rect_b + round_b,
            rect_sqft_board=rect_d,
            round_sqft_board=round_d,
            total_sqft_board=rect_d + round_d,
            buckets=tuple(self.buckets()),
            accessory_counts=dict(self.accessories),
            allowance_in=self.allowance_in,
        )

    def to_dict(self) -> dict[str, Any]:
        payload = self.summary().to_dict()
        payload["job"] = dict(self.job)
        payload["items"] = [
            {
                "id": it.id,
                "length_feet": it.length_feet,
                "shape": it.size.shape,
                "width_in": it.size.width_in,
                "height_in": it.size.height_in,
                "diameter_in": it.size.diameter_in,
                "system_type": it.size.system_type,
                "material_path": it.material_path,
                "location": it.location,
                "sqft": round(it.sqft(self.allowance_in), 4),
                "column_in": it.column(),
                "page_no": it.page_no,
            }
            for it in self.items
        ]
        return payload

    def price_blanket(
        self,
        adhesive: Adhesive | str,
        *,
        travel_hours_from_athens: float = 0.0,
        rates: Mapping[str, Any],
    ) -> RollResult:
        return price_blanket(
            self.summary().total_sqft_blanket,
            adhesive,
            travel_hours_from_athens=travel_hours_from_athens,
            rates=rates,
        )

    def price_board(self, *, rates: Mapping[str, Any]) -> BoardResult:
        return price_board(self.summary().total_sqft_board, rates=rates)

    def price_accessories(self, *, rates: Mapping[str, Any]):
        return price_accessories(self.accessories, rates=rates)


def takeoff_from_items(
    items: Iterable[TakeoffItem],
    *,
    allowance_in: float = DEFAULT_ALLOWANCE_IN,
    accessories: dict[str, float] | None = None,
) -> Takeoff:
    return Takeoff(
        items=list(items),
        accessories=dict(accessories or {}),
        allowance_in=allowance_in,
    )


def lf_by_calc1_column(
    takeoff: Takeoff,
    columns: Sequence[int] = RECT_COLUMNS_CALC1,
) -> dict[int, float]:
    """LF totals keyed like CALC1 row 13 (rect blanket only)."""
    totals = {c: 0.0 for c in columns}
    for item in takeoff.items:
        if item.material_path != "blanket" or item.size.shape != "RECT":
            continue
        totals[item.column()] += item.length_feet
    return totals
