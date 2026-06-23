"""
Pricebook loader. The SCHEMA is public; the NUMBERS are private. In dev we read
a gitignored file; in prod we read Secret Manager. The synthetic example book
is the only one tracked in git.
"""

import json
from dataclasses import dataclass
from typing import TYPE_CHECKING

from ..config import settings

if TYPE_CHECKING:
    from .models import Takeoff


@dataclass(frozen=True)
class UnitRate:
    unit_price: float          # all-in $ per unit (labor embedded, waste included)
    labor_hours_per_unit: float  # derived/internal only; never added to a bid


class Pricebook:
    def __init__(self, data: dict):
        self.version: str = data["version"]
        self.labor_rate: float = float(data["labor_rate"])              # $/hour (derived hours only)
        self.ohp_rate: float = float(data["ohp_rate"])                  # tenant OH&P fraction (QUICK markup)
        self.contingency_rate: float = float(data["contingency_rate"])  # added to subtotal
        self.outdoor_unit_adder: float = float(data["outdoor_unit_adder"])  # $/outdoor condensing unit
        self._rates: dict[str, dict[str, dict]] = data["rates"]

    def unit_rate(self, category: str, spec_key: str) -> UnitRate:
        try:
            r = self._rates[category][spec_key]
        except KeyError as exc:
            # Fail loud. A silent default is how you ship a scope-miss underbid.
            raise KeyError(
                f"No pricebook entry for category={category!r} spec_key={spec_key!r}"
            ) from exc
        return UnitRate(unit_price=float(r["unit_price"]),
                        labor_hours_per_unit=float(r["labor_hours_per_unit"]))

    def has(self, category: str, spec_key: str) -> bool:
        return spec_key in self._rates.get(category, {})

    def vocabulary(self) -> dict[str, list[str]]:
        """Category -> spec_keys, keys ONLY. Deliberately exposes no prices, so it
        is safe to hand to the LLM as a closed extraction vocabulary."""
        return {cat: sorted(specs) for cat, specs in self._rates.items()}

    def unknown_items(self, takeoff: "Takeoff") -> list[dict]:
        """Items whose (category, spec_key) the engine can't price. Lets the caller
        reject an unpriceable takeoff with the exact offenders, instead of letting
        it blow up later in PricingEngine."""
        return [
            {"category": it.category, "spec_key": it.spec_key}
            for it in takeoff.items
            if not self.has(it.category, it.spec_key)
        ]


def load_pricebook(tenant: str = "gi") -> Pricebook:
    if settings.pricebook_source == "secret":
        from ..services import secrets
        raw = secrets.access(settings.pricebook_secret)
        return Pricebook(json.loads(raw))

    with open(settings.pricebook_path, "r", encoding="utf-8") as fh:
        return Pricebook(json.load(fh))
