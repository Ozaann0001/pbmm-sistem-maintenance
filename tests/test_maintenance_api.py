from datetime import date

from conftest import key

from pbmm.core import db
from pbmm.maintenance.tables import HmForecast, PsPlan


def test_hour_meter_and_views(web):
    r = web.post("/api/hour-meters", headers=key("mekanik"), json={"unit": "WL-82", "day": str(date.today()), "hm": 4240})
    assert r.json()["valid"]
    assert web.get("/api/unit-status", headers=key("spv")).json()[0]["next_ps_hm"] == 4250
    for path in ("kpi", "budget?year=2026", "ps-plan?year=2027", "units"):
        assert web.get(f"/api/{path}", headers=key("spv")).status_code == 200
    assert "PBMM" in web.get("/").text


def test_ps_board_shows_missing_ps(web):
    with db.session() as s:
        s.add(db.Unit(code="WL-89", kind="Wheel loader", location="Area B"))
    with db.session() as s:
        s.add(HmForecast(unit="WL-89", year=2027, hm_start=5090, hm_per_month=100))
        s.add(PsPlan(unit="WL-89", month=date(2027, 3, 1), stage=250))
    board = web.get("/api/ps-board?year=2027", headers=key("planner")).json()
    assert [r["unit"] for r in board] == ["WL-89"]
    assert board[0]["plan"][0]["stage"] == 250
    assert [(m["stage"], m["at_hm"]) for m in board[0]["missing"]] == [(500, 5500), (250, 5750), (2000, 6000)]
    assert web.get("/api/years", headers=key("planner")).json()["ps"] == [2027]


def test_unit_detail(web):
    r = web.get("/api/unit-detail/WL-82", headers=key("mekanik"))
    assert r.status_code == 200 and r.json()["code"] == "WL-82"
    assert web.get("/api/unit-detail/XX-99", headers=key("mekanik")).status_code in (404, 422)
