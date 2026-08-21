"""SQLite persistence for projects, plan sets, page scales, and takeoff items."""

from __future__ import annotations

import json
import sqlite3
from pathlib import Path
from typing import Any

DEFAULT_DB_PATH = Path("data/giai.sqlite")


SCHEMA = """
CREATE TABLE IF NOT EXISTS project (
    id TEXT PRIMARY KEY,
    name TEXT NOT NULL,
    gc TEXT,
    engineer TEXT,
    address TEXT,
    bid_due_at TEXT,
    status TEXT NOT NULL DEFAULT 'estimating',
    lead_source TEXT,
    notes TEXT,
    job_json TEXT NOT NULL DEFAULT '{}',
    created_at TEXT NOT NULL DEFAULT (datetime('now'))
);

CREATE TABLE IF NOT EXISTS plan_set (
    id TEXT PRIMARY KEY,
    project_id TEXT NOT NULL REFERENCES project(id) ON DELETE CASCADE,
    filename TEXT NOT NULL,
    sha256 TEXT,
    page_count INTEGER NOT NULL DEFAULT 1,
    stored_path TEXT NOT NULL,
    created_at TEXT NOT NULL DEFAULT (datetime('now'))
);

CREATE TABLE IF NOT EXISTS page_scale (
    id TEXT PRIMARY KEY,
    plan_set_id TEXT NOT NULL REFERENCES plan_set(id) ON DELETE CASCADE,
    page_no INTEGER NOT NULL,
    feet_per_pdf_unit REAL NOT NULL,
    calibration_points TEXT NOT NULL,
    calibrated_at TEXT NOT NULL DEFAULT (datetime('now')),
    UNIQUE(plan_set_id, page_no)
);

CREATE TABLE IF NOT EXISTS takeoff_item (
    id TEXT PRIMARY KEY,
    project_id TEXT NOT NULL REFERENCES project(id) ON DELETE CASCADE,
    page_no INTEGER,
    shape TEXT NOT NULL,
    width_in REAL,
    height_in REAL,
    diameter_in REAL,
    system_type TEXT,
    location TEXT,
    material_path TEXT NOT NULL,
    linear_feet REAL NOT NULL,
    points_json TEXT NOT NULL DEFAULT '[]',
    created_at TEXT NOT NULL DEFAULT (datetime('now'))
);

CREATE TABLE IF NOT EXISTS accessory (
    project_id TEXT NOT NULL REFERENCES project(id) ON DELETE CASCADE,
    kind TEXT NOT NULL,
    quantity REAL NOT NULL,
    PRIMARY KEY (project_id, kind)
);
"""


def connect(path: Path | str = DEFAULT_DB_PATH) -> sqlite3.Connection:
    db_path = Path(path)
    db_path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(db_path, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    conn.executescript(SCHEMA)
    return conn


def row_to_dict(row: sqlite3.Row | None) -> dict[str, Any] | None:
    if row is None:
        return None
    return {k: row[k] for k in row.keys()}


def dump_json(value: Any) -> str:
    return json.dumps(value)


def load_json(value: str | None, default: Any) -> Any:
    if not value:
        return default
    return json.loads(value)
