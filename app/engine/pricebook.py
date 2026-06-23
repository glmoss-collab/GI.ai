"""
Pricebook loader. The SCHEMA is public; the NUMBERS are private. In dev we read
a gitignored file; in prod we read Secret Manager. The synthetic example book
is the only one tracked in git.

Every pricebook is structurally validated on construction — GI's own and any
the customer uploads — so a malformed book fails loud at load with a precise
message, instead of KeyError-ing deep inside pricing.
"""

import json
from dataclasses import dataclass
from typing import TYPE_CHECKING

from ..config import settings

if TYPE_CHECKING:
    from .models import Takeoff


class PricebookError(ValueError):
    """A pricebook (GI's or an uploaded one) is structurally invalid."""


@dataclass(frozen=True)
class UnitRate:
    unit_price: float            # all-in $ per unit (labor embedded, waste included)
    labor_hours_per_unit: float  # derived/internal only; never added to a bid
    unit: str                    # the unit this rate prices in, e.g. "sqft" | "lf" | "ea"


_REQUIRED_TOP = (
    "version", "labor_rate", "ohp_rate", "contingency_rate", "outdoor_unit_adder", "rates",
)
_REQUIRED_RATE = ("unit_price", "labor_hours_per_unit", "unit")


def _require_number(name: str, value: object) -> None:
    # bool is an int subclass; a True labor_rate is a bug, not a 1.
    if isinstance(value, bool) or not isinstance(value, (int, float)) or value < 0:
        raise PricebookError(f"{name} must be a number >= 0, got {value!r}")


def validate_pricebook(data: object) -> None:
    """Fail loud on a structurally invalid pricebook. Reused by the loader and by
    the (future) user-pricebook upload path, so an uploaded book is rejected at the
    door rather than mid-estimate."""
    if not isinstance(data, dict):
        raise PricebookError("pricebook must be a JSON object")

    for key in _REQUIRED_TOP:
        if key not in data:
            raise PricebookError(f"missing required key {key!r}")

    if not isinstance(data["version"], str) or not data["version"].strip():
        raise PricebookError("version must be a non-empty string")
    for key in ("labor_rate", "ohp_rate", "contingency_rate", "outdoor_unit_adder"):
        _require_number(key, data[key])

    rates = data["rates"]
    if not isinstance(rates, dict) or not rates:
        raise PricebookError("rates must be a non-empty object")
    for category, specs in rates.items():
        if not isinstance(specs, dict) or not specs:
            raise PricebookError(f"rates[{category!r}] must be a non-empty object")
        for spec_key, rate in specs.items():
            where = f"rates[{category!r}][{spec_key!r}]"
            if not isinstance(rate, dict):
                raise PricebookError(f"{where} must be an object")
            for field in _REQUIRED_RATE:
                if field not in rate:
                    raise PricebookError(f"{where} missing {field!r}")
            _require_number(f"{where}.unit_price", rate["unit_price"])
            _require_number(f"{where}.labor_hours_per_unit", rate["labor_hours_per_unit"])
            if not isinstance(rate["unit"], str) or not rate["unit"].strip():
                raise PricebookError(f"{where}.unit must be a non-empty string")


class Pricebook:
    def __init__(self, data: dict):
        validate_pricebook(data)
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
                        labor_hours_per_unit=float(r["labor_hours_per_unit"]),
                        unit=str(r["unit"]))

    def spec_counts(self) -> tuple[int, int]:
        """(category_count, spec_count) — for summaries that must not leak prices."""
        return len(self._rates), sum(len(specs) for specs in self._rates.values())


def load_pricebook(tenant: str = "gi") -> Pricebook:
    # A tenant's own uploaded pricebook wins over GI's default, when present.
    from ..services import pricebook_store
    uploaded = pricebook_store.get(tenant)
    if uploaded is not None:
        return Pricebook(uploaded)

    if settings.pricebook_source == "secret":
        from ..services import secrets
        raw = secrets.access(settings.pricebook_secret)
        return Pricebook(json.loads(raw))

    with open(settings.pricebook_path, "r", encoding="utf-8") as fh:
        return Pricebook(json.load(fh))
