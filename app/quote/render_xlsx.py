"""
XLSX renderer — the INTERNAL takeoff/quote sheet. Unlike the customer proposal,
this shows the full breakdown an estimator works from: rolled-up material lines
with unit prices and extensions, every total (incl. contingency and OH&P), the
out-of-scope exclusions, and derived labor hours for crew scheduling.
"""

from io import BytesIO

from openpyxl import Workbook
from openpyxl.styles import Font

from .models import QuoteDocument

_BOLD = Font(bold=True)


def _row(ws, *values, bold=False):
    ws.append(list(values))
    if bold:
        for cell in ws[ws.max_row]:
            cell.font = _BOLD


def to_xlsx(quote: QuoteDocument) -> bytes:
    p, est = quote.project, quote.estimate
    wb = Workbook()
    ws = wb.active
    ws.title = "Takeoff"

    _row(ws, "GUARANTEED INSULATION — Estimate Takeoff", bold=True)
    _row(ws, "Project", p.name)
    _row(ws, "Project ID", p.project_id)
    if p.phase:        _row(ws, "Phase / bid scope", p.phase)
    if p.location:     _row(ws, "Location", p.location)
    if p.customer:     _row(ws, "Customer", p.customer)
    if p.date:         _row(ws, "Date", p.date)
    if p.prepared_by:  _row(ws, "Prepared by", p.prepared_by)
    _row(ws, "Pricebook version", est.pricebook_version)
    _row(ws, "Mode", est.mode)
    _row(ws)

    # Material & quantity rollup — one row per spec.
    _row(ws, "Category", "Spec", "Qty", "Unit", "Unit Price", "Extension", bold=True)
    for m in est.material_summary:
        _row(ws, m.category, m.spec_key, m.quantity, m.unit, m.unit_price, m.extension)
    _row(ws)

    _row(ws, "Material subtotal", "", "", "", "", est.material_subtotal, bold=True)
    if est.outdoor_unit_total:
        _row(ws, "Outdoor units", "", "", "", "", est.outdoor_unit_total)
    if est.travel_cost:
        _row(ws, "Travel / mobilization", "", "", "", "", est.travel_cost)
    _row(ws, "Subtotal", "", "", "", "", est.subtotal)
    _row(ws, "Contingency", "", "", "", "", est.contingency)
    _row(ws, "OH&P", "", "", "", "", est.ohp)
    _row(ws, "TOTAL", "", "", "", "", est.total, bold=True)
    _row(ws)

    if est.excluded:
        _row(ws, "EXCLUSIONS (by others — not in this bid)", bold=True)
        _row(ws, "Category", "Spec", "Qty", "Unit", "Reason", bold=True)
        for x in est.excluded:
            _row(ws, x.category, x.spec_key, x.quantity, x.unit, x.reason)
        _row(ws)

    _row(ws, "Derived labor hours (internal — crew scheduling only)", est.derived_labor_hours)

    buf = BytesIO()
    wb.save(buf)
    return buf.getvalue()
