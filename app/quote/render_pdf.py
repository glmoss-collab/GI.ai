"""
PDF renderer — the CUSTOMER-facing formal proposal. Deliberately lump-sum: scope
of work (descriptions + quantities), a single Total Bid Price, and the exclusions
('by others'). No unit prices, no contingency/OH&P breakdown — those live in the
internal XLSX. (Decided with Garrett: keep the financial breakdown off the formal
quote.)
"""

from io import BytesIO

from reportlab.lib import colors
from reportlab.lib.pagesizes import letter
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.lib.units import inch
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

from .models import QuoteDocument

_NAVY = colors.HexColor("#1f3b57")
_ZEBRA = colors.HexColor("#f2f5f8")
_GRID = colors.HexColor("#cccccc")


def _humanize(s: str) -> str:
    return s.replace("_", " ").title()


def _money(v: float) -> str:
    return f"${v:,.2f}"


def to_pdf(quote: QuoteDocument) -> bytes:
    p, est = quote.project, quote.estimate
    buf = BytesIO()
    doc = SimpleDocTemplate(
        buf, pagesize=letter, title=f"Bid Proposal — {p.name}",
        leftMargin=0.75 * inch, rightMargin=0.75 * inch,
        topMargin=0.75 * inch, bottomMargin=0.75 * inch,
    )
    styles = getSampleStyleSheet()
    elems = [
        Paragraph("GUARANTEED INSULATION", styles["Title"]),
        Paragraph("Insulation Bid Proposal", styles["Heading2"]),
        Spacer(1, 12),
    ]

    info = [["Project:", p.name]]
    if p.phase:        info.append(["Bid scope / phase:", p.phase])
    if p.location:     info.append(["Location:", p.location])
    if p.customer:     info.append(["Prepared for:", p.customer])
    if p.date:         info.append(["Date:", p.date])
    if p.prepared_by:  info.append(["Prepared by:", p.prepared_by])
    info_tbl = Table(info, colWidths=[1.7 * inch, 4.4 * inch])
    info_tbl.setStyle(TableStyle([
        ("FONTNAME", (0, 0), (0, -1), "Helvetica-Bold"),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
    ]))
    elems += [info_tbl, Spacer(1, 16), Paragraph("Scope of Work", styles["Heading2"])]

    scope = [["Description", "Quantity"]]
    for m in est.material_summary:
        scope.append([f"{_humanize(m.category)} — {_humanize(m.spec_key)}",
                      f"{m.quantity:g} {m.unit}"])
    scope_tbl = Table(scope, colWidths=[4.6 * inch, 1.5 * inch])
    scope_tbl.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), _NAVY),
        ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
        ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, _ZEBRA]),
        ("GRID", (0, 0), (-1, -1), 0.5, _GRID),
        ("ALIGN", (1, 0), (1, -1), "RIGHT"),
        ("TOPPADDING", (0, 0), (-1, -1), 5),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
    ]))
    elems += [scope_tbl, Spacer(1, 16)]

    total_tbl = Table([["TOTAL BID PRICE", _money(est.total)]], colWidths=[4.6 * inch, 1.5 * inch])
    total_tbl.setStyle(TableStyle([
        ("FONTNAME", (0, 0), (-1, -1), "Helvetica-Bold"),
        ("FONTSIZE", (0, 0), (-1, -1), 13),
        ("BACKGROUND", (0, 0), (-1, -1), _NAVY),
        ("TEXTCOLOR", (0, 0), (-1, -1), colors.white),
        ("ALIGN", (1, 0), (1, -1), "RIGHT"),
        ("TOPPADDING", (0, 0), (-1, -1), 8),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 8),
    ]))
    elems += [total_tbl, Spacer(1, 18)]

    if est.excluded:
        elems.append(Paragraph("Exclusions (by others — not included in this bid)",
                               styles["Heading2"]))
        for x in est.excluded:
            elems.append(Paragraph(f"• {_humanize(x.category)} — {_humanize(x.spec_key)}",
                                   styles["BodyText"]))
        elems.append(Spacer(1, 12))

    elems.append(Paragraph(
        "This proposal covers external mechanical insulation as described above. "
        "Pricing valid for 30 days from the date shown.", styles["BodyText"]))

    doc.build(elems)
    return buf.getvalue()
