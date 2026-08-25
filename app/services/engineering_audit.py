"""Conservative, explainable insulation review.

This is an estimator aid, not an engineering determination. Findings are based
on explicit takeoff assemblies and never silently change scope or pricing.
"""

from ..engine.models import AuditFinding, Takeoff


def audit_takeoff(takeoff: Takeoff) -> list[AuditFinding]:
    findings: list[AuditFinding] = []
    for item in takeoff.items:
        refs = item.source_refs
        key = item.spec_key.lower()
        category = item.category.lower()
        if category == "duct_wrap" and "1.5in" in key:
            findings.append(AuditFinding(
                severity="warning",
                title="Verify installed duct R-value",
                detail="The selected 1.5-inch duct wrap may not satisfy every exterior or unconditioned-space requirement.",
                recommendation="Confirm location, climate zone, installed R-value, compression and the adopted energy code with the engineer of record.",
                source_refs=refs,
            ))
        if "chilled" in category or "cold" in key:
            findings.append(AuditFinding(
                severity="info",
                title="Review condensation-control thickness",
                detail="Cold-service insulation performance depends on ambient design conditions and vapor-barrier continuity.",
                recommendation="Run a project-specific condensation calculation and detail continuous vapor sealing at fittings, valves and penetrations.",
                source_refs=refs,
            ))
        if item.confidence < 0.75:
            findings.append(AuditFinding(
                severity="warning",
                title="Low-confidence quantity requires field review",
                detail=f"The extracted {item.category} quantity has {item.confidence:.0%} confidence.",
                recommendation="Verify scale, sheet revision and measured routing before issuing the bid.",
                source_refs=refs,
            ))
    if not findings:
        findings.append(AuditFinding(
            severity="info",
            title="No automated exceptions found",
            detail="The rule review found no obvious conflict in the extracted assemblies.",
            recommendation="Confirm governing code, climate zone and contract requirements before issue.",
        ))
    return findings
