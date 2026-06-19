"""
The brain, as code. Scope filter and mode selection — the two rules that decide
*what* gets priced and *how* before any number is computed. No pricing values
live here; see docs/RULES.md for the canonical narrative these encode.
"""

from __future__ import annotations

from pydantic import BaseModel

from .models import TakeoffItem

# --- Scope filter (RULES.md §1) ---------------------------------------------
# GI bids EXTERNAL mechanical insulation only. These categories are always out
# of scope: they are reported as exclusions, never priced, never silently dropped.
SCOPE_EXCLUSIONS: frozenset[str] = frozenset({
    "duct_liner",          # internal acoustic/thermal lining
    "plumbing_insulation",  # Division 22
    "fire_sprinkler",       # fire sprinkler piping
    "underground_pipe",     # underground piping
})


def apply_scope_filter(
    items: list[TakeoffItem],
) -> tuple[list[TakeoffItem], list[TakeoffItem]]:
    """Split a takeoff into (in_scope, excluded). Excluded items are returned,
    not discarded, so the quote can list them as 'by others'."""
    kept = [it for it in items if it.category not in SCOPE_EXCLUSIONS]
    excluded = [it for it in items if it.category in SCOPE_EXCLUSIONS]
    return kept, excluded


# --- Mode selection (RULES.md §2.1) -----------------------------------------
# Counter-signals force QUICK regardless of any DETAILED signal. Multifamily /
# residential renovation is ALWAYS QUICK — DETAILED SF pricing under-scopes
# per-unit repetitive ductwork by ~50%.
_QUICK_BUILDING_TYPES: frozenset[str] = frozenset({
    "apartment", "dorm", "multifamily", "student_housing",
})


class ModeSignals(BaseModel):
    """Project-level inputs to the QUICK/DETAILED decision. All optional; absent
    signals are treated as 'not present'."""
    engineer_profile_match: bool = False
    building_type: str | None = None          # e.g. "apartment", "lab", "office"
    is_renovation: bool = False
    over_large_project_threshold: bool = False
    dual_section_spec_split: bool = False
    multi_system_piping_over_2in: bool = False
    institutional_or_government_owner: bool = False
    per_unit_dx_no_central_plant: bool = False
    condensate_only_many_units: bool = False
    explicit_user_request_detailed: bool = False


def select_mode(s: ModeSignals) -> str:
    """Return 'QUICK' or 'DETAILED' per RULES.md §2.1. Counter-signals win."""
    bt = (s.building_type or "").lower()

    # Counter-signals: force QUICK regardless of DETAILED signals.
    if bt in _QUICK_BUILDING_TYPES or s.is_renovation:
        return "QUICK"
    if s.per_unit_dx_no_central_plant:
        return "QUICK"
    if s.condensate_only_many_units:
        return "QUICK"

    # DETAILED signals: any one is sufficient.
    detailed = (
        s.engineer_profile_match
        or bt in {"lab", "research", "medical_research"}
        or s.over_large_project_threshold
        or s.dual_section_spec_split
        or s.multi_system_piping_over_2in
        or s.institutional_or_government_owner
        or s.explicit_user_request_detailed
    )
    return "DETAILED" if detailed else "QUICK"
