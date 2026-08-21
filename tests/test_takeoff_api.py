"""Local takeoff API: persist a job, recompute SQFT on read, export xlsx."""

from __future__ import annotations

import apps.api.main as takeoff_api
import pytest
from fastapi.testclient import TestClient

from giai_core.geometry import sqft


@pytest.fixture
def client(tmp_path, monkeypatch):
    takeoff_api.DATA_DIR = tmp_path
    takeoff_api.DB_PATH = tmp_path / "giai.sqlite"
    takeoff_api.UPLOAD_DIR = tmp_path / "plans"
    takeoff_api._conn = None
    with TestClient(takeoff_api.app) as c:
        yield c
    if takeoff_api._conn is not None:
        takeoff_api._conn.close()
        takeoff_api._conn = None


def test_health(client: TestClient):
    assert client.get("/api/health").json() == {"status": "ok"}


def test_rates_are_synthetic(client: TestClient):
    data = client.get("/api/rates").json()
    blob = str(data)
    assert "SYNTHETIC" in blob


def test_create_and_list_projects(client: TestClient):
    created = client.post("/api/projects", json={"name": "Rhodes"}).json()
    assert created["name"] == "Rhodes"
    listed = client.get("/api/projects").json()
    assert len(listed) == 1
    assert listed[0]["id"] == created["id"]


def test_items_sqft_recomputed_on_read(client: TestClient):
    pid = client.post("/api/projects", json={"name": "Job"}).json()["id"]
    payload = [
        {
            "tag": "10x10",
            "linear_feet": 100,
            "material_path": "blanket",
            "points": [[0, 0], [10, 0]],
        }
    ]
    saved = client.put(f"/api/projects/{pid}/items", json=payload).json()
    assert saved["blanket"]["total_sqft"] == pytest.approx(425.0)
    assert saved["items"][0]["sqft"] == pytest.approx(425.0)
    # SQFT is not accepted as input — only derived.
    assert "sqft" not in payload[0]


def test_round_and_board_split(client: TestClient):
    pid = client.post("/api/projects", json={"name": "Job"}).json()["id"]
    client.put(
        f"/api/projects/{pid}/items",
        json=[
            {"tag": "10x10", "linear_feet": 100, "material_path": "blanket"},
            {"tag": '14" RD', "linear_feet": 20, "material_path": "blanket"},
            {"tag": "24x12", "linear_feet": 10, "material_path": "board"},
        ],
    )
    data = client.get(f"/api/projects/{pid}/items").json()
    assert data["blanket"]["rect_sqft"] == pytest.approx(425.0)
    assert data["blanket"]["round_sqft"] == pytest.approx(sqft('14" RD', 20), abs=1e-3)
    assert data["board"]["total_sqft"] == pytest.approx(sqft("24x12", 10), abs=1e-3)


def test_accessories_and_export(client: TestClient):
    pid = client.post(
        "/api/projects", json={"name": "ExportMe", "job": {"estimator": "GM"}}
    ).json()["id"]
    client.put(
        f"/api/projects/{pid}/items",
        json=[{"tag": "10x10", "linear_feet": 100, "material_path": "blanket"}],
    )
    client.put(f"/api/projects/{pid}/accessories", json={"counts": {"diffuser": 4}})
    resp = client.post(f"/api/projects/{pid}/export.xlsx", json={"adhesive": "fsk_tape"})
    assert resp.status_code == 200
    assert "spreadsheetml" in resp.headers["content-type"]
    assert resp.content[:2] == b"PK"


def test_scale_verify_rejects_two_percent_disagreement(client: TestClient):
    pid = client.post("/api/projects", json={"name": "Job"}).json()["id"]
    plan = client.post(
        f"/api/projects/{pid}/plans",
        files={"file": ("sheet.pdf", b"%PDF-1.4 demo", "application/pdf")},
    ).json()
    bad = client.put(
        f"/api/projects/{pid}/plans/{plan['id']}/pages/1/scale",
        json={
            "feet_per_pdf_unit": 0.1,
            "calibration_points": [[0, 0], [10, 0]],
            "known_feet": 10,
            "verify_feet": 10.3,
        },
    )
    assert bad.status_code == 422
    assert bad.json()["detail"]["error"] == "scale_disagreement"


def test_missing_project_is_404(client: TestClient):
    assert client.get("/api/projects/nope").status_code == 404


def test_item_without_size_is_400(client: TestClient):
    pid = client.post("/api/projects", json={"name": "Job"}).json()["id"]
    resp = client.put(
        f"/api/projects/{pid}/items",
        json=[{"linear_feet": 10, "material_path": "blanket"}],
    )
    assert resp.status_code == 400
