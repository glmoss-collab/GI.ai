"""Firestore persistence. Isolated per tenant — never cross tenants in a query."""

import logging

from google.cloud import firestore as fs

from ..config import settings
from ..engine.models import Estimate

log = logging.getLogger("estimate-api.firestore")
_client: fs.Client | None = None


def _c() -> fs.Client:
    global _client
    if _client is None:
        _client = fs.Client(project=settings.gcp_project or None)
    return _client


def save_estimate(tenant: str, project_id: str, estimate: Estimate) -> None:
    try:
        (_c().collection("tenants").document(tenant)
             .collection("estimates").document(project_id)
             .set(estimate.model_dump()))
    except Exception:  # noqa: BLE001 — telemetry must never break the request
        log.exception("save_estimate failed (non-fatal)")
