"""
Per-tenant pricebook storage. A customer can upload their own pricebook; it is
validated before storage and kept private, never in git. Every book — GI's and
the customer's — is the proprietary part of the system, so this dev backend
writes to a gitignored local dir and the prod backend is a private GCS bucket
(drop-in swap; the get/put contract stays the same).
"""

import json
from pathlib import Path

from ..config import settings
from ..engine.pricebook import validate_pricebook


def _dir() -> Path:
    return Path(settings.tenant_pricebook_dir)


def _path(tenant: str) -> Path:
    # tenant comes from verified auth, but never trust it as a path component.
    safe = tenant.replace("\\", "_").replace("/", "_").replace("..", "_")
    if not safe:
        raise ValueError("empty tenant")
    return _dir() / f"{safe}.pricebook.json"


def put(tenant: str, data: dict) -> None:
    """Validate then store the tenant's pricebook. Never persists an invalid book."""
    validate_pricebook(data)  # raises PricebookError on bad input
    _dir().mkdir(parents=True, exist_ok=True)
    _path(tenant).write_text(json.dumps(data, indent=2), encoding="utf-8")


def get(tenant: str) -> dict | None:
    """The tenant's uploaded pricebook, or None if they have not uploaded one."""
    path = _path(tenant)
    if not path.exists():
        return None
    return json.loads(path.read_text(encoding="utf-8"))


def exists(tenant: str) -> bool:
    return _path(tenant).exists()
