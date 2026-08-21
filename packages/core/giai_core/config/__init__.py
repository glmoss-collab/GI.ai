"""Versioned rate files. No GI production constants live in Python source."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

_DIR = Path(__file__).resolve().parent
EXAMPLE_RATES_PATH = _DIR / "rates.example.json"
LEGACY_TABLES_PATH = _DIR / "legacy_sqft_per_lf.json"


def load_rates(path: str | Path | None = None) -> dict[str, Any]:
    """Load a rates JSON. Defaults to the SYNTHETIC example shipped in-repo."""
    target = Path(path) if path is not None else EXAMPLE_RATES_PATH
    data = json.loads(target.read_text())
    if path is None and "SYNTHETIC" not in json.dumps(data):
        raise ValueError("example rates file lost its SYNTHETIC marker")
    return data


def load_legacy_tables() -> dict[str, Any]:
    return json.loads(LEGACY_TABLES_PATH.read_text())
