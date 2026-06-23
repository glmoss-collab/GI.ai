"""Typed contracts shared across the engine. No pricing values live here."""

from typing import Literal

from pydantic import BaseModel, Field


class TakeoffItem(BaseModel):
    category: str          # e.g. "duct_wrap", "pipe_insulation", "equipment"
    spec_key: str          # pricebook lookup key, e.g. "fiberglass_1.5in"
    quantity: float = Field(ge=0)
    unit: str              # "sqft", "lf", "ea"


class Takeoff(BaseModel):
    project_id: str
    mode: Literal["QUICK", "DETAILED"]
    items: list[TakeoffItem]
    # Outdoor condensing units (ACCU/RTU/condenser). The outdoor-unit adder is
    # applied per unit even when the spec is silent (RULES.md §6).
    outdoor_units: int = Field(default=0, ge=0)


class Adjustments(BaseModel):
    """Per-quote overrides an estimator dials in to finalize a bid (the 'sliders').
    Absent fields fall back to the pricebook, so an empty Adjustments() is a no-op.

    Labor is embedded in the all-in unit_price (RULES.md §6) — there is no separate
    labor line to scale, so the labor lever IS a unit-price override."""
    # category -> spec_key -> overriding all-in unit price for THIS quote only.
    unit_price_overrides: dict[str, dict[str, float]] = Field(default_factory=dict)
    travel_cost: float = Field(default=0.0, ge=0)        # flat mobilization/travel add
    ohp_rate: float | None = Field(default=None, ge=0)   # override OH&P+profit rate
    contingency_rate: float | None = Field(default=None, ge=0)

    def unit_price_for(self, category: str, spec_key: str, default: float) -> float:
        return self.unit_price_overrides.get(category, {}).get(spec_key, default)


class EstimateLine(BaseModel):
    category: str
    spec_key: str
    quantity: float
    unit: str
    unit_price: float      # all-in $/unit (labor embedded)
    extension: float       # unit_price * quantity
    labor_hours: float     # DERIVED, internal-only (crew scheduling); not in any total


class ExcludedItem(BaseModel):
    """An out-of-scope takeoff item, reported rather than priced (RULES.md §1)."""
    category: str
    spec_key: str
    quantity: float
    unit: str
    reason: str


class MaterialLine(BaseModel):
    """One material rolled up across the whole bid scope: every takeoff line for the
    same spec collapsed into a single 'N units of X' row. This is the per-project
    material & quantity view an estimator verifies against the actual scope."""
    category: str
    spec_key: str
    unit: str
    quantity: float        # summed across all in-scope lines for this spec
    unit_price: float      # all-in $/unit (constant per spec)
    extension: float       # summed extensions (Σ over the bid == material_subtotal)


class Estimate(BaseModel):
    project_id: str                # which bid scope this estimate belongs to
    mode: str
    pricebook_version: str
    lines: list[EstimateLine]
    material_summary: list[MaterialLine]   # QTY/material rollup, one row per spec
    excluded: list[ExcludedItem]
    material_subtotal: float       # Σ extensions
    outdoor_unit_total: float      # outdoor_units * outdoor_unit_adder
    travel_cost: float = 0.0       # estimator-entered travel/mobilization (Adjustments)
    subtotal: float                # material_subtotal + outdoor_unit_total + travel_cost
    contingency: float             # subtotal * contingency_rate
    ohp: float                     # subtotal * ohp_rate (QUICK markup)
    total: float                   # subtotal + contingency + ohp
    derived_labor_hours: float     # Σ derived line labor hours; internal only
