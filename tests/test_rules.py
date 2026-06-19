"""Scope filter + mode selection — the rules that decide what/how before pricing."""

from app.engine.models import TakeoffItem
from app.engine.rules import ModeSignals, apply_scope_filter, select_mode


def _item(category):
    return TakeoffItem(category=category, spec_key="x", quantity=1, unit="ea")


def test_scope_filter_separates_excluded_categories():
    items = [_item("duct_wrap"), _item("duct_liner"),
             _item("plumbing_insulation"), _item("pipe_insulation")]
    kept, excluded = apply_scope_filter(items)
    assert {i.category for i in kept} == {"duct_wrap", "pipe_insulation"}
    assert {i.category for i in excluded} == {"duct_liner", "plumbing_insulation"}


def test_scope_filter_never_drops_items():
    items = [_item("duct_wrap"), _item("fire_sprinkler"), _item("underground_pipe")]
    kept, excluded = apply_scope_filter(items)
    assert len(kept) + len(excluded) == len(items)  # nothing silently dropped


def test_mode_detailed_on_lab():
    assert select_mode(ModeSignals(building_type="lab")) == "DETAILED"


def test_mode_detailed_on_engineer_profile_match():
    assert select_mode(ModeSignals(engineer_profile_match=True)) == "DETAILED"


def test_multifamily_renovation_forces_quick():
    # Counter-signal wins even when a DETAILED signal is also present.
    s = ModeSignals(building_type="apartment", is_renovation=True,
                    over_large_project_threshold=True,
                    institutional_or_government_owner=True)
    assert select_mode(s) == "QUICK"


def test_condensate_only_many_units_forces_quick():
    s = ModeSignals(condensate_only_many_units=True, multi_system_piping_over_2in=True)
    assert select_mode(s) == "QUICK"


def test_default_is_quick():
    assert select_mode(ModeSignals()) == "QUICK"
