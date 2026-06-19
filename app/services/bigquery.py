"""
BigQuery telemetry. This is the de-identified PRODUCT stream (deltas, modes,
win/loss) that can improve the shared engine — kept separate from isolated
tenant content. Do not log GI's actual rates here.
"""

import logging

from google.cloud import bigquery as bq

from ..config import settings
from ..engine.models import Estimate, Takeoff

log = logging.getLogger("estimate-api.bigquery")
_client: bq.Client | None = None


def _c() -> bq.Client:
    global _client
    if _client is None:
        _client = bq.Client(project=settings.gcp_project or None)
    return _client


def log_estimate(tenant: str, takeoff: Takeoff, estimate: Estimate) -> None:
    row = {
        "tenant": tenant,
        "project_id": takeoff.project_id,
        "mode": estimate.mode,
        "pricebook_version": estimate.pricebook_version,
        "line_count": len(estimate.lines),
        "total": estimate.total,   # GI's own total; fine for GI's own dataset
    }
    table = f"{settings.gcp_project}.{settings.bq_dataset}.estimates"
    try:
        errors = _c().insert_rows_json(table, [row])
        if errors:
            log.error("bigquery insert errors: %s", errors)
    except Exception:  # noqa: BLE001
        log.exception("log_estimate failed (non-fatal)")
