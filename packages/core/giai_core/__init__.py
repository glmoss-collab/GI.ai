"""GI.ai estimation core — framework-free geometry, takeoff, and pricing."""

from .geometry import (
    DEFAULT_ALLOWANCE_IN,
    LEGACY_ALLOWANCE_IN,
    DuctSize,
    parse_tag,
    sqft,
    sqft_per_lf,
)
from .pricing import Adhesive, RollResult, BoardResult, price_blanket, price_board
from .takeoff import Takeoff, TakeoffItem

__all__ = [
    "DEFAULT_ALLOWANCE_IN",
    "LEGACY_ALLOWANCE_IN",
    "DuctSize",
    "parse_tag",
    "sqft",
    "sqft_per_lf",
    "Adhesive",
    "RollResult",
    "BoardResult",
    "price_blanket",
    "price_board",
    "Takeoff",
    "TakeoffItem",
]
