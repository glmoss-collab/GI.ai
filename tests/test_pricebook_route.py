"""PUT/GET /pricebook with a temp per-tenant store — no GCS, no real filesystem
pollution. Responses are summaries only; rates are never echoed back."""

import copy
import json
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app.config import settings
from app.deps import current_user
from app.main import app

EXAMPLE = json.loads(Path("pricebooks/example.pricebook.json").read_text())

CUSTOM = {
    "version": "acme-1.0",
    "labor_rate": 60.0, "ohp_rate": 0.20, "contingency_rate": 0.05,
    "outdoor_unit_adder": 500.0,
    "rates": {
        "duct_wrap": {"mineral_wool_2in": {"unit_price": 2.5, "labor_hours_per_unit": 0.03, "unit": "sqft"}},
    },
}


def _as_gi_user():
    return {"email": "tester@gi", "tenant": "gi"}


@pytest.fixture
def client(monkeypatch, tmp_path):
    monkeypatch.setattr(settings, "tenant_pricebook_dir", str(tmp_path))
    app.dependency_overrides[current_user] = _as_gi_user
    try:
        yield TestClient(app)
    finally:
        app.dependency_overrides.clear()


def test_upload_valid_pricebook(client):
    resp = client.put("/pricebook", json=CUSTOM)
    assert resp.status_code == 200
    body = resp.json()
    assert body == {"tenant": "gi", "version": "acme-1.0", "source": "uploaded",
                    "category_count": 1, "spec_count": 1}
    assert "unit_price" not in resp.text          # rates never echoed back


def test_upload_invalid_pricebook_rejected(client):
    bad = copy.deepcopy(CUSTOM)
    del bad["contingency_rate"]
    resp = client.put("/pricebook", json=bad)
    assert resp.status_code == 422
    assert "contingency_rate" in resp.json()["detail"]


def test_get_returns_default_when_nothing_uploaded(client):
    resp = client.get("/pricebook")
    assert resp.status_code == 200
    body = resp.json()
    assert body["source"] == "default"
    assert body["version"] == EXAMPLE["version"]
    assert (body["category_count"], body["spec_count"]) == (3, 4)


def test_get_reflects_uploaded_after_put(client):
    client.put("/pricebook", json=CUSTOM)
    resp = client.get("/pricebook")
    assert resp.json()["source"] == "uploaded"
    assert resp.json()["version"] == "acme-1.0"
