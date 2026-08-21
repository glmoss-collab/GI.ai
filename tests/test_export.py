"""Excel export writes CALC1-shaped sheets the estimator can open."""

from io import BytesIO

import pytest
from openpyxl import load_workbook

from giai_core.config import load_rates
from giai_core.export import export_workbook
from giai_core.geometry import sqft
from giai_core.pricing import Adhesive
from giai_core.takeoff import Takeoff

RATES = load_rates()


def _job() -> Takeoff:
    t = Takeoff(
        job={
            "name": "Demo School",
            "location": "Athens",
            "contractor": "Test GC",
            "estimator": "GM",
        }
    )
    t.add_tag("10x10", 100)
    t.add_tag("24x12", 40)
    t.add_tag('14" RD', 20)
    t.add_tag("20x20", 30, material_path="board")
    t.accessories = {"diffuser": 3, "outdoor_unit_ajac": 1, "drain": 2}
    return t


def test_export_has_expected_sheets():
    wb = export_workbook(_job(), rates=RATES, adhesive=Adhesive.FSK_TAPE)
    assert wb.sheetnames == ["Job_Config", "CALC1", "calc2", "Priced_Summary"]


def test_job_config_carries_job_fields_not_hardcoded_prices():
    wb = export_workbook(_job(), rates=RATES)
    ws = wb["Job_Config"]
    assert ws["B4"].value == "Demo School"
    assert ws["B7"].value == "GM"
    # Roll bases come from the rates file, not literals in export.py.
    assert ws["B18"].value == RATES["adhesive"]["fsk_tape"]


def test_calc1_summary_matches_engine():
    t = _job()
    wb = export_workbook(t, rates=RATES)
    ws = wb["CALC1"]
    assert ws["B9"].value == pytest.approx(sqft("10x10", 100) + sqft("24x12", 40), abs=0.01)
    assert ws["B10"].value == pytest.approx(sqft('14" RD', 20), abs=0.01)
    assert ws["B11"].value == pytest.approx(t.summary().total_sqft_blanket, abs=0.01)


def test_calc2_gets_board_only():
    t = _job()
    wb = export_workbook(t, rates=RATES)
    ws = wb["calc2"]
    assert ws["B11"].value == pytest.approx(t.summary().total_sqft_board, abs=0.01)


def test_priced_summary_matches_price_blanket():
    t = _job()
    priced = t.price_blanket(Adhesive.FSK_TAPE, travel_hours_from_athens=0, rates=RATES)
    wb = export_workbook(t, rates=RATES, adhesive=Adhesive.FSK_TAPE)
    ws = wb["Priced_Summary"]
    assert ws["B6"].value == priced.rolls
    assert ws["B8"].value == pytest.approx(priced.cost)


def test_export_round_trips_via_bytes():
    wb = export_workbook(_job(), rates=RATES)
    buf = BytesIO()
    wb.save(buf)
    buf.seek(0)
    reloaded = load_workbook(buf)
    assert "CALC1" in reloaded.sheetnames
    assert reloaded["Job_Config"]["B4"].value == "Demo School"


def test_export_saves_path(tmp_path):
    path = tmp_path / "job.xlsx"
    export_workbook(_job(), rates=RATES, path=str(path))
    assert path.exists()
    assert path.stat().st_size > 0
