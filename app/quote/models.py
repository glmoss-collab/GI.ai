"""
Quote presentation models. This layer is deliberately OUTSIDE app/engine: it
arranges an already-priced Estimate together with project metadata for output,
and computes no prices of its own. Renderers (xlsx/pdf) read a QuoteDocument and
produce bytes.
"""

from pydantic import BaseModel

from ..engine.models import Estimate


class ProjectInfo(BaseModel):
    """The project identity a quote refers to (RULES.md §3 — bid scope ≠ project
    total, so phase/customer matter)."""
    project_id: str
    name: str
    location: str | None = None
    date: str | None = None          # ISO date string, estimator-supplied
    customer: str | None = None      # the GC / owner this bid goes to
    phase: str | None = None         # e.g. "PH1" — the actual bid boundary
    prepared_by: str | None = None   # estimator name


class QuoteDocument(BaseModel):
    """Everything a renderer needs: who the bid is for, and the priced result."""
    project: ProjectInfo
    estimate: Estimate
