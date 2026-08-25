"""End-to-end /extract route: GCS, pdftotext, and the LLM are all stubbed, but the
real pricebook + real vocabulary validation run, so the closed-vocabulary guarantee
is genuinely exercised."""

import pytest
from fastapi.testclient import TestClient

from app.deps import current_user
from app.engine.models import Takeoff
from app.main import app
from app.services import claude_extract, gcs, pdf_text


def _as_gi_user():
    return {"email": "tester@gi", "tenant": "gi"}


@pytest.fixture
def client(monkeypatch):
    app.dependency_overrides[current_user] = _as_gi_user
    monkeypatch.setattr(gcs, "download_bytes", lambda path: b"%PDF fake bytes")
    monkeypatch.setattr(pdf_text, "pdf_bytes_to_text", lambda data, **kw: "DUCT SCHEDULE ...")
    try:
        yield TestClient(app)
    finally:
        app.dependency_overrides.clear()


def _req(object_path="gi/P1/drawings.pdf"):
    return {"project_id": "P1", "object_path": object_path, "mode": "QUICK"}


def test_happy_path_returns_priceable_takeoff(client, monkeypatch):
    good = Takeoff(project_id="P1", mode="QUICK", items=[
        {"category": "duct_wrap", "spec_key": "fiberglass_1.5in", "quantity": 100, "unit": "sqft"},
    ])
    monkeypatch.setattr(claude_extract, "extract_takeoff", lambda *a, **k: good)

    resp = client.post("/extract", json=_req())
    assert resp.status_code == 200
    body = resp.json()
    assert body["project_id"] == "P1"
    assert body["items"][0]["spec_key"] == "fiberglass_1.5in"


def test_default_mode_is_quick(client, monkeypatch):
    captured = {}

    def stub(project_id, text, *, mode, vocabulary):
        captured["mode"] = mode
        return Takeoff(project_id=project_id, mode=mode, items=[
            {"category": "duct_wrap", "spec_key": "fiberglass_1.5in", "quantity": 1, "unit": "sqft"},
        ])

    monkeypatch.setattr(claude_extract, "extract_takeoff", stub)
    resp = client.post("/extract", json={"project_id": "P1", "object_path": "gi/P1/drawings.pdf"})
    assert resp.status_code == 200
    assert captured["mode"] == "QUICK"
    assert resp.json()["mode"] == "QUICK"


def test_detailed_mode_returns_501(client, monkeypatch):
    called = {"n": 0}

    def stub(*a, **k):
        called["n"] += 1
        raise AssertionError("extract_takeoff must not run for DETAILED")

    monkeypatch.setattr(claude_extract, "extract_takeoff", stub)
    resp = client.post("/extract", json={**_req(), "mode": "DETAILED"})
    assert resp.status_code == 501
    assert "not yet supported" in resp.json()["detail"]
    assert called["n"] == 0


def test_rejects_object_path_outside_tenant(client):
    resp = client.post("/extract", json=_req(object_path="acme/P1/drawings.pdf"))
    assert resp.status_code == 403


def test_unpriceable_item_is_rejected_with_offender(client, monkeypatch):
    bad = Takeoff(project_id="P1", mode="QUICK", items=[
        {"category": "duct_wrap", "spec_key": "unobtanium_9in", "quantity": 1, "unit": "sqft"},
    ])
    monkeypatch.setattr(claude_extract, "extract_takeoff", lambda *a, **k: bad)

    resp = client.post("/extract", json=_req())
    assert resp.status_code == 422
    assert resp.json()["detail"]["unknown"] == [
        {"category": "duct_wrap", "spec_key": "unobtanium_9in"},
    ]


def test_pdf_failure_returns_422(client, monkeypatch):
    def boom(data, **kw):
        raise pdf_text.PdfExtractionError("scanned PDF")
    monkeypatch.setattr(pdf_text, "pdf_bytes_to_text", boom)

    resp = client.post("/extract", json=_req())
    assert resp.status_code == 422


def test_extraction_failure_returns_502(client, monkeypatch):
    def boom(*a, **k):
        raise claude_extract.ExtractionError("model refused")
    monkeypatch.setattr(claude_extract, "extract_takeoff", boom)

    resp = client.post("/extract", json=_req())
    assert resp.status_code == 502
