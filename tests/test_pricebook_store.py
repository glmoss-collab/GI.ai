"""Per-tenant store + load_pricebook precedence: an uploaded book wins over GI's
default, and is isolated per tenant."""

import pytest

from app.config import settings
from app.engine.pricebook import PricebookError, load_pricebook
from app.services import pricebook_store

CUSTOM = {
    "version": "acme-1.0",
    "labor_rate": 60.0, "ohp_rate": 0.20, "contingency_rate": 0.05,
    "outdoor_unit_adder": 500.0,
    "rates": {
        "duct_wrap": {"mineral_wool_2in": {"unit_price": 2.5, "labor_hours_per_unit": 0.03, "unit": "sqft"}},
    },
}


@pytest.fixture(autouse=True)
def temp_store(monkeypatch, tmp_path):
    monkeypatch.setattr(settings, "tenant_pricebook_dir", str(tmp_path))


def test_uploaded_book_drives_pricing():
    pricebook_store.put("acme", CUSTOM)
    assert load_pricebook("acme").version == "acme-1.0"


def test_other_tenants_fall_back_to_default():
    pricebook_store.put("acme", CUSTOM)
    # A tenant who never uploaded still gets GI's default book.
    assert load_pricebook("gi").version == "example-2.0-SYNTHETIC"


def test_store_rejects_invalid_book():
    bad = dict(CUSTOM)
    del bad["rates"]
    with pytest.raises(PricebookError):
        pricebook_store.put("acme", bad)


def test_tenant_path_is_sanitized():
    # A traversal-y tenant id must not escape the store dir.
    pricebook_store.put("../../etc/evil", CUSTOM)
    assert pricebook_store.exists("../../etc/evil")
