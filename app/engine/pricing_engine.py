"""
Deterministic pricing. Same takeoff + same pricebook -> byte-identical estimate,
every time. The engine has no text input and no model call, which is exactly why
adversarial instructions buried in a spec PDF cannot move a number here.

Bid math (QUICK mode), per docs/RULES.md §7. All rates come from the pricebook;
none are hardcoded:

    1. scope filter        -> price in-scope items; report excluded items
    2. material_subtotal   = Σ (unit_price × quantity)      # all-in, labor embedded
    3. outdoor_unit_total  = outdoor_units × outdoor_unit_adder
    4. subtotal            = material_subtotal + outdoor_unit_total
    5. contingency         = subtotal × contingency_rate
    6. ohp                 = subtotal × ohp_rate            # parallel adder, not compounded
    7. total               = subtotal + contingency + ohp

Labor hours are DERIVED for crew scheduling only and are never added to the bid
(labor is already embedded in the all-in unit price — adding it double-counts).
"""

from .models import Adjustments, Estimate, EstimateLine, ExcludedItem, MaterialLine, Takeoff
from .pricebook import Pricebook
from .rules import SCOPE_EXCLUSIONS, apply_scope_filter


class PricingEngine:
    def __init__(self, pricebook: Pricebook):
        self.pb = pricebook

    def price(self, takeoff: Takeoff, adjustments: Adjustments | None = None) -> Estimate:
        adj = adjustments or Adjustments()   # empty == no-op; all values fall back to pricebook
        in_scope, out_of_scope = apply_scope_filter(takeoff.items)

        excluded = [
            ExcludedItem(
                category=it.category, spec_key=it.spec_key,
                quantity=it.quantity, unit=it.unit,
                reason=f"out of scope ({it.category}) — external mechanical insulation only",
            )
            for it in out_of_scope
        ]

        lines: list[EstimateLine] = []
        material_subtotal = 0.0
        derived_labor_hours = 0.0

        for item in in_scope:
            rate = self.pb.unit_rate(item.category, item.spec_key)
            if item.unit != rate.unit:
                # A unit mismatch (e.g. lf priced as sqft) is a silent underbid waiting
                # to happen — fail loud, exactly like a missing spec.
                raise ValueError(
                    f"unit mismatch for {item.category}/{item.spec_key}: takeoff has "
                    f"{item.unit!r} but pricebook prices in {rate.unit!r}"
                )
            unit_price = adj.unit_price_for(item.category, item.spec_key, rate.unit_price)
            extension = round(unit_price * item.quantity, 2)
            labor_hours = round(rate.labor_hours_per_unit * item.quantity, 2)

            material_subtotal += extension
            derived_labor_hours += labor_hours
            lines.append(EstimateLine(
                category=item.category, spec_key=item.spec_key,
                quantity=item.quantity, unit=item.unit,
                unit_price=unit_price, extension=extension,
                labor_hours=labor_hours,
            ))

        material_subtotal = round(material_subtotal, 2)
        outdoor_unit_total = round(takeoff.outdoor_units * self.pb.outdoor_unit_adder, 2)
        travel_cost = round(adj.travel_cost, 2)
        subtotal = round(material_subtotal + outdoor_unit_total + travel_cost, 2)

        # Adjustment rates override the pricebook for this quote only; absent ones fall back.
        contingency_rate = adj.contingency_rate if adj.contingency_rate is not None else self.pb.contingency_rate
        ohp_rate = adj.ohp_rate if adj.ohp_rate is not None else self.pb.ohp_rate
        contingency = round(subtotal * contingency_rate, 2)
        ohp = round(subtotal * ohp_rate, 2)
        total = round(subtotal + contingency + ohp, 2)

        return Estimate(
            project_id=takeoff.project_id,
            mode=takeoff.mode, pricebook_version=self.pb.version,
            lines=lines, material_summary=self._rollup(lines), excluded=excluded,
            material_subtotal=material_subtotal,
            outdoor_unit_total=outdoor_unit_total, travel_cost=travel_cost,
            subtotal=subtotal, contingency=contingency, ohp=ohp, total=total,
            derived_labor_hours=round(derived_labor_hours, 2),
        )

    @staticmethod
    def _rollup(lines: list[EstimateLine]) -> list[MaterialLine]:
        """Collapse priced lines into one row per (category, spec_key, unit), summing
        quantity and extension. Deterministic order; Σ extension == material_subtotal."""
        agg: dict[tuple[str, str, str], dict] = {}
        for ln in lines:
            key = (ln.category, ln.spec_key, ln.unit)
            bucket = agg.setdefault(
                key, {"unit_price": ln.unit_price, "quantity": 0.0, "extension": 0.0}
            )
            bucket["quantity"] = round(bucket["quantity"] + ln.quantity, 2)
            bucket["extension"] = round(bucket["extension"] + ln.extension, 2)
        return [
            MaterialLine(category=c, spec_key=s, unit=u,
                         quantity=agg[(c, s, u)]["quantity"],
                         unit_price=agg[(c, s, u)]["unit_price"],
                         extension=agg[(c, s, u)]["extension"])
            for (c, s, u) in sorted(agg)
        ]


__all__ = ["PricingEngine", "SCOPE_EXCLUSIONS"]
