from datetime import timedelta

import pytest
from conftest import key

from pbmm.core import db

DAY = str(db.today() - timedelta(days=1))
TEXT = "WL-82 | 4.240,5 | Ganti hose lift cylinder | RFU"


def send(web, text=TEXT, role="mekanik", **more):
    return web.post("/api/daily-reports", headers=key(role), json={"day": DAY, "text": text, **more})


def work(web):
    return [(r["work"], r["status"]) for r in web.get("/api/unit-detail/WL-82", headers=key("spv")).json()["reports"]]


def test_report_fills_hour_meter_and_unit_history(web):
    r = send(web).json()
    assert r["saved"] == 1 and r["duplicate"] is False and r["lines"][0]["problem"] is None
    assert web.get("/api/unit-status", headers=key("spv")).json()[0]["hm"] == 4240.5
    assert work(web) == [("Ganti hose lift cylinder", "RFU")]


def test_same_report_twice_is_stored_once(web):
    send(web)
    again = send(web, text=f"\n  {TEXT}  \n").json()
    assert again["duplicate"] is True and again["saved"] == 0
    assert len(web.get("/api/daily-reports", headers=key("spv")).json()) == 1


def test_rejected_line_can_be_sent_again_after_the_unit_is_registered(web):
    line = "DZ-77 | - | Cek oli | RFU"
    assert send(web, text=line).json()["saved"] == 0
    with db.session() as s:
        s.add(db.Unit(code="DZ-77", kind="Bulldozer"))
    again = send(web, text=line).json()
    assert again["saved"] == 1 and again["duplicate"] is False
    assert send(web, text=line).json()["duplicate"] is True
    assert len(web.get("/api/daily-reports", headers=key("spv")).json()) == 1


def test_message_id_marks_a_resend_even_if_the_text_changed(web):
    send(web, message_id="A1")
    assert send(web, text=TEXT + " ", message_id="A1").json()["duplicate"] is True
    assert send(web, text=TEXT, message_id="A2").json()["duplicate"] is False


def test_correction_updates_the_line_instead_of_adding_one(web):
    send(web, text="WL-82 | 4240 | Ganti hose | SERVICE")
    send(web, text="WL-82 | 4241 | Ganti hose | RFU")
    assert work(web) == [("Ganti hose", "RFU")]
    assert web.get("/api/unit-status", headers=key("spv")).json()[0]["hm"] == 4241


@pytest.mark.parametrize("line,problem", [
    ("WL-82 | 4240 | Ganti hose", "4 bagian"), ("DZ-77 | 10 | Cek oli | RFU", "tidak ada di daftar unit"),
    ("WL-82 | empat ribu | Cek oli | RFU", "HM"),
    ("WL-82 | -5 | Cek oli | RFU", "HM"), ("WL-82 | 4240 | Cek oli | SIAP", "Status"), ("WL-82 | 4240 | | RFU", "Pekerjaan"),
])
def test_wrong_line_is_explained_and_the_rest_is_saved(web, line, problem):
    r = send(web, text=f"{line}\nwl 82 | - | Washing | rfu").json()
    assert problem in r["lines"][0]["problem"] and r["saved"] == 1
    assert work(web) == [("Washing", "RFU")]
    assert web.get("/api/daily-reports", headers=key("spv")).json()[0]["raw"].startswith(line)


def test_impossible_hour_meter_is_flagged(web):
    web.post("/api/hour-meters", headers=key("mekanik"), json={"unit": "WL-82", "day": str(db.today() - timedelta(days=3)), "hm": 4240})
    r = send(web, text="WL-82 | 4000 | Washing | RFU").json()
    assert "HM turun" in r["lines"][0]["problem"]
    assert web.get("/api/unit-status", headers=key("spv")).json()[0]["hm"] == 4240


def test_check_only_stores_nothing(web):
    r = send(web, check_only=True).json()
    assert r["lines"][0]["problem"] is None
    assert work(web) == [] and web.get("/api/daily-reports", headers=key("spv")).json() == []
    assert web.get("/api/unit-status", headers=key("spv")).json()[0]["hm"] is None


def test_report_limits(web):
    assert send(web, role="qhse").status_code == 403
    assert send(web, text="  \n ").status_code == 422
    future = {"day": str(db.today() + timedelta(days=1)), "text": TEXT}
    assert web.post("/api/daily-reports", headers=key("mekanik"), json=future).status_code == 422
