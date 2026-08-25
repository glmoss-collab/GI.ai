"""Typed contracts shared across the engine. No pricing values live here."""

from typing import Literal

from pydantic import BaseModel, Field


class TakeoffItem(BaseModel):
    category: str          # e.g. "duct_wrap", "pipe_insulation", "equipment"
    spec_key: str          # pricebook lookup key, e.g. "fiberglass_1.5in"
    quantity: float = Field(ge=0)
    unit: str              # "sqft", "lf", "ea"
    confidence: float = Field(default=0.85, ge=0, le=1)
    source_refs: list[str] = Field(default_factory=list)


class Takeoff(BaseModel):
    project_id: str
    mode: Literal["QUICK", "DETAILED"]
    items: list[TakeoffItem]
    # Outdoor condensing units (ACCU/RTU/condenser). The outdoor-unit adder is
    # applied per unit even when the spec is silent (RULES.md §6).
    outdoor_units: int = Field(default=0, ge=0)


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


class Estimate(BaseModel):
    mode: str
    pricebook_version: str
    lines: list[EstimateLine]
    excluded: list[ExcludedItem]
    material_subtotal: float       # Σ extensions
    outdoor_unit_total: float      # outdoor_units * outdoor_unit_adder
    subtotal: float                # material_subtotal + outdoor_unit_total
    contingency: float             # subtotal * contingency_rate
    ohp: float                     # subtotal * ohp_rate (QUICK markup)
    total: float                   # subtotal + contingency + ohp
    derived_labor_hours: float     # Σ derived line labor hours; internal only


class AuditFinding(BaseModel):
    severity: Literal["info", "warning", "critical"]
    title: str
    detail: str
    recommendation: str
    source_refs: list[str] = Field(default_factory=list)


class ProjectAnalysis(BaseModel):
    project_id: str
    filename: str
    takeoff: Takeoff
    estimate: Estimate
    audit: list[AuditFinding]
    assumptions: list[str]
    bid_package: dict
