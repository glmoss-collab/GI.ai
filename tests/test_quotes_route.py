"""POST /quotes end to end: real pricing + real XLSX render, GCS stubbed."""

import pytest
from fastapi.testclient import TestClient

from app.deps import current_user
from app.main import app
from app.services import gcs


def _as_gi_user():
    return {"email": "tester@gi", "tenant": "gi"}


@pytest.fixture
def client(monkeypatch):
    app.dependency_overrides[current_user] = _as_gi_user
    captured = {}
    monkeypatch.setattr(gcs, "upload_bytes",
                        lambda bucket, path, data, content_type: captured.update(
                            bucket=bucket, path=path, data=data, content_type=content_type))
    monkeypatch.setattr(gcs, "signed_download_url",
                        lambda bucket, path, **kw: f"https://signed/{path}")
    try:
        yield TestClient(app), captured
    finally:
        app.dependency_overrides.clear()


def _payload(formats=None):
    body = {
        "project": {"project_id": "PH1", "name": "Maple Apartments", "phase": "PH1"},
        "takeoff": {"project_id": "PH1", "mode": "QUICK", "items": [
            {"category": "duct_wrap", "spec_key": "fiberglass_1.5in", "quantity": 100, "unit": "sqft"},
        ]},
    }
    if formats is not None:
        body["formats"] = formats
    return body


def test_quote_xlsx_priced_stored_and_linked(client):
    cl, captured = client
    resp = cl.post("/quotes", json=_payload())
    assert resp.status_code == 200
    body = resp.json()
    assert body["project_id"] == "PH1"
    assert body["total"] == 125.0                         # 100*1.00 -> +10 cont +15 ohp
    assert body["downloads"]["xlsx"] == "https://signed/gi/PH1/quote.xlsx"
    # Stored a real xlsx (zip magic) with the right content type.
    assert captured["data"][:2] == b"PK"
    assert "spreadsheetml" in captured["content_type"]


def test_quote_pdf_is_rendered_and_stored(client):
    cl, captured = client
    resp = cl.post("/quotes", json=_payload(formats=["pdf"]))
    assert resp.status_code == 200
    assert resp.json()["downloads"]["pdf"] == "https://signed/gi/PH1/quote.pdf"
    assert captured["data"][:4] == b"%PDF"               # a real PDF was stored
    assert captured["content_type"] == "application/pdf"


def test_adjustments_change_quoted_total(client):
    cl, _ = client
    body = _payload()
    body["adjustments"] = {"travel_cost": 50.0}          # 100 material + 50 travel
    resp = cl.post("/quotes", json=body)
    # subtotal 150 -> contingency 15 + ohp 22.5 -> total 187.5
    assert resp.json()["total"] == 187.5


def test_project_takeoff_mismatch_rejected(client):
    cl, _ = client
    bad = _payload()
    bad["takeoff"]["project_id"] = "DIFFERENT"
    assert cl.post("/quotes", json=bad).status_code == 400


def test_invalid_format_rejected(client):
    cl, _ = client
    # An unknown format is rejected by request validation (only xlsx/pdf allowed).
    assert cl.post("/quotes", json=_payload(formats=["csv"])).status_code == 422
