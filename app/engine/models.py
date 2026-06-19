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


class EstimateLine(BaseModel):
    category: str
    spec_key: str
    quantity: float
    unit: str
    material: float
    labor_hours: float
    labor_cost: float
    line_total: float


class Estimate(BaseModel):
    mode: str
    pricebook_version: str
    lines: list[EstimateLine]
    material_total: float
    labor_total: float
    subtotal: float
    ohp: float
    total: float
