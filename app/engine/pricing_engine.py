"""
Deterministic pricing. Same takeoff + same pricebook -> byte-identical estimate,
every time. The engine has no text input and no model call, which is exactly why
adversarial instructions buried in a spec PDF cannot move a number here.
"""

from .models import Estimate, EstimateLine, Takeoff
from .pricebook import Pricebook


class PricingEngine:
    def __init__(self, pricebook: Pricebook):
        self.pb = pricebook

    def price(self, takeoff: Takeoff) -> Estimate:
        lines: list[EstimateLine] = []
        material_total = 0.0
        labor_total = 0.0

        for item in takeoff.items:
            rate = self.pb.unit_rate(item.category, item.spec_key)
            material = round(rate.material * item.quantity, 2)
            labor_hours = round(rate.labor_hours_per_unit * item.quantity, 2)
            labor_cost = round(labor_hours * self.pb.labor_rate, 2)
            line_total = round(material + labor_cost, 2)

            material_total += material
            labor_total += labor_cost
            lines.append(EstimateLine(
                category=item.category, spec_key=item.spec_key,
                quantity=item.quantity, unit=item.unit,
                material=material, labor_hours=labor_hours,
                labor_cost=labor_cost, line_total=line_total,
            ))

        subtotal = round(material_total + labor_total, 2)
        ohp = round(subtotal * self.pb.ohp_rate, 2)
        total = round(subtotal + ohp, 2)

        return Estimate(
            mode=takeoff.mode, pricebook_version=self.pb.version, lines=lines,
            material_total=round(material_total, 2),
            labor_total=round(labor_total, 2),
            subtotal=subtotal, ohp=ohp, total=total,
        )
