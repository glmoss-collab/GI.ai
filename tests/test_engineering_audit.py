from app.engine.models import Takeoff
from app.services.engineering_audit import audit_takeoff


def test_flags_low_confidence_and_thin_duct_wrap():
    takeoff = Takeoff(project_id="P1", mode="QUICK", items=[{
        "category": "duct_wrap",
        "spec_key": "fiberglass_1.5in",
        "quantity": 100,
        "unit": "sqft",
        "confidence": 0.65,
        "source_refs": ["M2.3"],
    }])
    findings = audit_takeoff(takeoff)
    assert {finding.severity for finding in findings} == {"warning"}
    assert all(finding.source_refs == ["M2.3"] for finding in findings)


def test_clean_takeoff_returns_review_reminder():
    takeoff = Takeoff(project_id="P1", mode="QUICK", items=[{
        "category": "pipe_insulation",
        "spec_key": "fiberglass_1.0in",
        "quantity": 20,
        "unit": "lf",
    }])
    findings = audit_takeoff(takeoff)
    assert findings[0].title == "No automated exceptions found"
