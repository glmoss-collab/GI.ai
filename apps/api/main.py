"""FastAPI on 127.0.0.1:8787 — projects, plan upload, takeoff items, xlsx export."""

from __future__ import annotations

import hashlib
import os
import sqlite3
from contextlib import asynccontextmanager
from io import BytesIO
from pathlib import Path
from typing import Any, Literal
from uuid import uuid4

from fastapi import FastAPI, File, HTTPException, UploadFile
from fastapi.responses import FileResponse, Response
from pydantic import BaseModel, Field

from giai_core.config import load_rates
from giai_core.export import export_workbook
from giai_core.geometry import DuctSize, parse_tag
from giai_core.pricing import Adhesive
from giai_core.takeoff import Takeoff, TakeoffItem

from . import db as database

HOST = "127.0.0.1"
PORT = 8787
DATA_DIR = Path(os.environ.get("GIAI_DATA_DIR", "data"))
DB_PATH = DATA_DIR / "giai.sqlite"
UPLOAD_DIR = DATA_DIR / "plans"
RATES_PATH = os.environ.get("GIAI_RATES_PATH")
_conn = None


@asynccontextmanager
async def lifespan(_app: FastAPI):
    get_conn()
    yield
    global _conn
    if _conn is not None:
        _conn.close()
        _conn = None


app = FastAPI(title="GI.ai takeoff", version="0.1.0", lifespan=lifespan)


def get_conn():
    global _conn
    if _conn is None:
        DATA_DIR.mkdir(parents=True, exist_ok=True)
        UPLOAD_DIR.mkdir(parents=True, exist_ok=True)
        _conn = database.connect(DB_PATH)
    return _conn


class ProjectIn(BaseModel):
    name: str
    gc: str | None = None
    engineer: str | None = None
    address: str | None = None
    bid_due_at: str | None = None
    status: str = "estimating"
    lead_source: str | None = None
    notes: str | None = None
    job: dict[str, Any] = Field(default_factory=dict)


class ScaleIn(BaseModel):
    feet_per_pdf_unit: float = Field(gt=0)
    calibration_points: list[list[float]]
    known_feet: float | None = None
    verify_feet: float | None = None


class ItemIn(BaseModel):
    id: str | None = None
    page_no: int | None = None
    tag: str | None = None
    shape: Literal["RECT", "ROUND"] | None = None
    width_in: float | None = None
    height_in: float | None = None
    diameter_in: float | None = None
    system_type: str | None = None
    location: str | None = None
    material_path: Literal["blanket", "board"] = "blanket"
    linear_feet: float = Field(ge=0)
    points: list[list[float]] = Field(default_factory=list)


class AccessoriesIn(BaseModel):
    counts: dict[str, float]


class ExportIn(BaseModel):
    adhesive: str = Adhesive.FSK_TAPE.value
    travel_hours_from_athens: float = 0.0
    allowance_in: float | None = None


@app.get("/api/health")
def health() -> dict[str, str]:
    return {"status": "ok"}


@app.get("/api/rates")
def rates() -> dict[str, Any]:
    """SYNTHETIC example rates unless GIAI_RATES_PATH points at a local file."""
    return load_rates(RATES_PATH)


@app.get("/api/projects")
def list_projects() -> list[dict[str, Any]]:
    rows = get_conn().execute("SELECT * FROM project ORDER BY created_at DESC").fetchall()
    return [_project_out(r) for r in rows]


@app.post("/api/projects", status_code=201)
def create_project(body: ProjectIn) -> dict[str, Any]:
    pid = uuid4().hex
    conn = get_conn()
    conn.execute(
        """
        INSERT INTO project (id, name, gc, engineer, address, bid_due_at, status,
                             lead_source, notes, job_json)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (
            pid,
            body.name,
            body.gc,
            body.engineer,
            body.address,
            body.bid_due_at,
            body.status,
            body.lead_source,
            body.notes,
            database.dump_json(body.job),
        ),
    )
    conn.commit()
    return _get_project(pid)


@app.get("/api/projects/{project_id}")
def get_project(project_id: str) -> dict[str, Any]:
    return _get_project(project_id)


@app.patch("/api/projects/{project_id}")
def patch_project(project_id: str, body: ProjectIn) -> dict[str, Any]:
    _require_project(project_id)
    conn = get_conn()
    conn.execute(
        """
        UPDATE project SET name=?, gc=?, engineer=?, address=?, bid_due_at=?,
            status=?, lead_source=?, notes=?, job_json=?
        WHERE id=?
        """,
        (
            body.name,
            body.gc,
            body.engineer,
            body.address,
            body.bid_due_at,
            body.status,
            body.lead_source,
            body.notes,
            database.dump_json(body.job),
            project_id,
        ),
    )
    conn.commit()
    return _get_project(project_id)


@app.post("/api/projects/{project_id}/plans", status_code=201)
async def upload_plan(project_id: str, file: UploadFile = File(...)) -> dict[str, Any]:
    _require_project(project_id)
    if not file.filename:
        raise HTTPException(400, "filename required")
    dest_dir = UPLOAD_DIR / project_id
    dest_dir.mkdir(parents=True, exist_ok=True)
    dest = dest_dir / file.filename
    content = await file.read()
    dest.write_bytes(content)
    digest = hashlib.sha256(content).hexdigest()
    pid = uuid4().hex
    conn = get_conn()
    conn.execute(
        """
        INSERT INTO plan_set (id, project_id, filename, sha256, page_count, stored_path)
        VALUES (?, ?, ?, ?, ?, ?)
        """,
        (pid, project_id, file.filename, digest, 1, str(dest)),
    )
    conn.commit()
    return {
        "id": pid,
        "project_id": project_id,
        "filename": file.filename,
        "sha256": digest,
        "stored_path": str(dest),
    }


@app.get("/api/projects/{project_id}/plans")
def list_plans(project_id: str) -> list[dict[str, Any]]:
    _require_project(project_id)
    rows = (
        get_conn()
        .execute(
            "SELECT * FROM plan_set WHERE project_id=? ORDER BY created_at",
            (project_id,),
        )
        .fetchall()
    )
    return [database.row_to_dict(r) for r in rows]  # type: ignore[misc]


@app.get("/api/projects/{project_id}/plans/{plan_id}/file")
def download_plan(project_id: str, plan_id: str) -> FileResponse:
    _require_project(project_id)
    row = (
        get_conn()
        .execute(
            "SELECT * FROM plan_set WHERE id=? AND project_id=?",
            (plan_id, project_id),
        )
        .fetchone()
    )
    if row is None:
        raise HTTPException(404, "plan not found")
    path = Path(row["stored_path"])
    if not path.exists():
        raise HTTPException(404, "plan file missing on disk")
    return FileResponse(path, filename=row["filename"], media_type="application/pdf")


@app.put("/api/projects/{project_id}/plans/{plan_id}/pages/{page_no}/scale")
def put_scale(project_id: str, plan_id: str, page_no: int, body: ScaleIn) -> dict[str, Any]:
    _require_project(project_id)
    if body.verify_feet is not None and body.known_feet:
        disagreement = abs(body.verify_feet - body.known_feet) / body.known_feet
        if disagreement > 0.02:
            raise HTTPException(
                422,
                detail={
                    "error": "scale_disagreement",
                    "message": (
                        "Verify measurement disagrees with the calibration by "
                        f"{disagreement:.1%}. A mis-calibrated page is the most "
                        "expensive error this tool can make."
                    ),
                    "disagreement": disagreement,
                },
            )
    sid = uuid4().hex
    conn = get_conn()
    conn.execute(
        """
        INSERT INTO page_scale (id, plan_set_id, page_no, feet_per_pdf_unit, calibration_points)
        VALUES (?, ?, ?, ?, ?)
        ON CONFLICT(plan_set_id, page_no) DO UPDATE SET
            feet_per_pdf_unit=excluded.feet_per_pdf_unit,
            calibration_points=excluded.calibration_points,
            calibrated_at=datetime('now')
        """,
        (
            sid,
            plan_id,
            page_no,
            body.feet_per_pdf_unit,
            database.dump_json(body.calibration_points),
        ),
    )
    conn.commit()
    return {
        "plan_set_id": plan_id,
        "page_no": page_no,
        "feet_per_pdf_unit": body.feet_per_pdf_unit,
    }


@app.get("/api/projects/{project_id}/items")
def list_items(project_id: str) -> dict[str, Any]:
    return _takeoff_payload(project_id)


@app.put("/api/projects/{project_id}/items")
def replace_items(project_id: str, items: list[ItemIn]) -> dict[str, Any]:
    """Replace the whole takeoff item list (canvas save). SQFT is recomputed on read."""
    _require_project(project_id)
    conn = get_conn()
    conn.execute("DELETE FROM takeoff_item WHERE project_id=?", (project_id,))
    for raw in items:
        size = _size_from_item(raw)
        iid = raw.id or uuid4().hex
        conn.execute(
            """
            INSERT INTO takeoff_item (
                id, project_id, page_no, shape, width_in, height_in, diameter_in,
                system_type, location, material_path, linear_feet, points_json
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                iid,
                project_id,
                raw.page_no,
                size.shape,
                size.width_in,
                size.height_in,
                size.diameter_in,
                size.system_type or raw.system_type,
                raw.location,
                raw.material_path,
                raw.linear_feet,
                database.dump_json(raw.points),
            ),
        )
    conn.commit()
    return _takeoff_payload(project_id)


@app.put("/api/projects/{project_id}/accessories")
def put_accessories(project_id: str, body: AccessoriesIn) -> dict[str, Any]:
    _require_project(project_id)
    conn = get_conn()
    conn.execute("DELETE FROM accessory WHERE project_id=?", (project_id,))
    for kind, qty in body.counts.items():
        conn.execute(
            "INSERT INTO accessory (project_id, kind, quantity) VALUES (?, ?, ?)",
            (project_id, kind, qty),
        )
    conn.commit()
    return _takeoff_payload(project_id)


@app.post("/api/projects/{project_id}/export.xlsx")
def export_xlsx(project_id: str, body: ExportIn | None = None) -> Response:
    body = body or ExportIn()
    takeoff = _load_takeoff(project_id)
    if body.allowance_in is not None:
        takeoff.allowance_in = body.allowance_in
    rates = load_rates(RATES_PATH)
    wb = export_workbook(
        takeoff,
        rates=rates,
        adhesive=body.adhesive,
        travel_hours_from_athens=body.travel_hours_from_athens,
    )
    buf = BytesIO()
    wb.save(buf)
    filename = f"{takeoff.job.get('name') or project_id}_takeoff.xlsx"
    return Response(
        content=buf.getvalue(),
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


def _size_from_item(raw: ItemIn) -> DuctSize:
    if raw.tag:
        return parse_tag(raw.tag)
    if raw.shape == "RECT" and raw.width_in and raw.height_in:
        return DuctSize(
            shape="RECT",
            width_in=raw.width_in,
            height_in=raw.height_in,
            system_type=raw.system_type,
        )
    if raw.shape == "ROUND" and raw.diameter_in:
        return DuctSize(
            shape="ROUND",
            diameter_in=raw.diameter_in,
            system_type=raw.system_type,
        )
    raise HTTPException(400, "item needs a tag or complete RECT/ROUND dimensions")


def _require_project(project_id: str) -> sqlite3.Row:
    row = get_conn().execute("SELECT * FROM project WHERE id=?", (project_id,)).fetchone()
    if row is None:
        raise HTTPException(404, "project not found")
    return row


def _get_project(project_id: str) -> dict[str, Any]:
    row = _require_project(project_id)
    return _project_out(row)


def _project_out(row) -> dict[str, Any]:
    data = database.row_to_dict(row)
    assert data is not None
    data["job"] = database.load_json(data.pop("job_json"), {})
    return data


def _load_takeoff(project_id: str) -> Takeoff:
    row = _require_project(project_id)
    items_rows = (
        get_conn()
        .execute("SELECT * FROM takeoff_item WHERE project_id=?", (project_id,))
        .fetchall()
    )
    acc_rows = (
        get_conn()
        .execute("SELECT kind, quantity FROM accessory WHERE project_id=?", (project_id,))
        .fetchall()
    )
    items: list[TakeoffItem] = []
    for r in items_rows:
        size = DuctSize(
            shape=r["shape"],
            width_in=r["width_in"],
            height_in=r["height_in"],
            diameter_in=r["diameter_in"],
            system_type=r["system_type"],
        )
        items.append(
            TakeoffItem(
                id=r["id"],
                length_feet=r["linear_feet"],
                size=size,
                material_path=r["material_path"],
                location=r["location"],
                points=database.load_json(r["points_json"], []),
                page_no=r["page_no"],
            )
        )
    accessories = {r["kind"]: r["quantity"] for r in acc_rows}
    job = database.load_json(row["job_json"], {})
    job.setdefault("name", row["name"])
    return Takeoff(items=items, accessories=accessories, job=job)


def _takeoff_payload(project_id: str) -> dict[str, Any]:
    return _load_takeoff(project_id).to_dict()
