"""Nilai tepat di batas aturan. Kesalahan < dan <= tidak terlihat dari nilai yang jauh dari batas."""

from datetime import date, datetime, timedelta

import pytest
from sqlalchemy import select

from pbmm.core import alerts
from pbmm.maintenance import importers, kpi, ps, rules
from pbmm.maintenance.tables import Breakdown, Budget, Cost, HmForecast, HourMeter, MaintenanceOrder, OilSample, PsPlan, PurchaseItem

NOV = (date(2026, 11, 1), date(2026, 11, 30))


@pytest.mark.parametrize("hm,due", [(9700, True), (9699, False)])
def test_ps_is_due_from_fifty_hours(s, today, hm, due):
    importers.add_hour_meter(s, "DZ-91", today, hm)
    assert bool(rules.ps_due(s, today)) is due


@pytest.mark.parametrize("fe,level", [(29.9, "NORMAL"), (30, "CAUTION"), (59.9, "CAUTION"), (60, "CRITICAL")])
def test_oil_limits_include_the_limit(fe, level):
    assert rules.oil_level("HYDRAULIC", {"fe": fe})[0] == level


@pytest.mark.parametrize("days,late", [(14, False), (15, True)])
def test_oil_sample_may_take_fourteen_days(s, today, days, late):
    day = date(2026, 6, 1)
    s.add(OilSample(lab_no="A", unit="WL-82", component="ENGINE", sampled=day, received=day + timedelta(days=days), lab_status="NORMAL", results={}))
    s.flush()
    assert bool(rules.oil(s, today)) is late


@pytest.mark.parametrize("age,found", [(180, True), (181, False)])
def test_repeat_failure_window(s, today, age, found):
    for no, day in (("1", today - timedelta(days=age)), ("2", today)):
        s.add(MaintenanceOrder(mo_no=no, unit="DZ-91", kind="CM", component="Hose", failure_code="HOSE", created=day))
    s.flush()
    assert bool(rules.repeat_failure(s, today)) is found


@pytest.mark.parametrize("age,found", [(30, 1), (31, 0)])
def test_rejected_hour_meter_is_listed_for_thirty_days(s, today, age, found):
    s.add(HourMeter(unit="DZ-91", day=today - timedelta(days=age), hm=1, valid=False, note="HM turun"))
    s.flush()
    assert len([f for f in rules.hour_meter(s, today) if f.rule == "hm_invalid"]) == found


@pytest.mark.parametrize("actual,over", [(125, False), (126, True)])
def test_budget_limit_itself_is_allowed(s, monkeypatch, actual, over):
    monkeypatch.setitem(rules.config.load("maintenance")["budget"], "over_threshold", 0.25)
    month = date(2026, 1, 1)
    s.add_all([Cost(unit="DZ-91", month=month, amount=actual), Budget(unit="DZ-91", month=month, amount=100)])
    s.add_all([Cost(unit="WL-89", month=month, amount=50), Budget(unit="WL-89", month=month, amount=0)])  # budget nol tidak dibagi
    s.flush()
    assert [f.subject for f in rules.budget(s, month)] == (["DZ-91"] if over else [])


def test_price_at_the_limit_is_not_an_outlier(s, today):
    s.add_all([PurchaseItem(year=2026, line=i, item_id="x", name="Item", qty=1, uom="EA", price_usd=10) for i in range(5)])
    s.flush()
    assert rules.purchase_plan(s, today) == []


def test_plan_gap_covers_the_running_year(s):
    s.add(HmForecast(unit="WL-89", year=2027, hm_start=5090, hm_per_month=100))
    s.flush()
    assert rules.ps_plan_gap(s, date(2027, 6, 1)) and not rules.ps_plan_gap(s, date(2028, 1, 1))


def test_last_expected_ps_is_the_hour_meter_of_december():
    assert [x.at_hm for x in ps.expected_services(5000, 50, 2027)] == [5250, 5500]
    assert [x.at_hm for x in ps.expected_services(4950, 100, 2027)][-1] == 6000
    assert [x.at_hm for x in ps.expected_services(5150, 100, 2027)][-1] == 6250


@pytest.mark.parametrize("month,matched", [(5, True), (6, False)])
def test_plan_may_be_two_months_off(month, matched):
    row = PsPlan(unit="WL-89", month=date(2027, month, 1), stage=250)  # batas 5.250 jatuh di bulan Maret
    assert (5250 in [e.at_hm for _, e in ps.match_plan([row], 5090, 100, 2027)[0]]) is matched


def test_kpi_pm_counts_seven_days_as_on_time(s):
    plan = date(2026, 11, 10)
    rows = [("1", "DZ-91", "PM", 7), ("2", "DZ-91", "PM", 8), ("3", "DZ-91", "CM", 0), ("4", "WL-89", "PM", 0)]
    s.add_all([MaintenanceOrder(mo_no=n, unit=u, kind=k, created=plan, planned=plan, finished=plan + timedelta(days=d)) for n, u, k, d in rows])
    s.flush()
    got = {r["unit"]: r["pm_compliance"] for r in kpi.by_unit(s, *NOV)}
    assert got == {"DZ-91": 0.5, "WL-89": 1, "WL-82": None}


def test_kpi_breakdowns_at_the_edges_of_the_period(s):
    s.add_all([
        Breakdown(unit="DZ-91", component="Mulai tepat di awal", started=datetime(2026, 11, 1), ended=datetime(2026, 11, 1, 6)),
        Breakdown(unit="WL-89", component="Dari bulan lalu", started=datetime(2026, 10, 30), ended=datetime(2026, 11, 2)),
        HourMeter(unit="DZ-91", day=NOV[0], hm=100),
    ])
    s.flush()
    r = {x["unit"]: x for x in kpi.by_unit(s, *NOV)}
    assert r["DZ-91"]["mttr_hours"] == 6
    assert r["DZ-91"]["run_hours"] is None  # satu hour meter belum cukup untuk jam operasi
    assert r["WL-89"]["pa"] == pytest.approx(1 - 24 / 720) and r["WL-89"]["mttr_hours"] is None


def test_webhook_gets_open_alerts_once(s, monkeypatch):
    sent = []

    class Ok:
        def raise_for_status(self):
            pass

    monkeypatch.setenv("ALERT_WEBHOOK_URL", "http://webhook.test")
    monkeypatch.setattr(alerts.httpx, "post", lambda url, json, timeout: sent.append(json["text"]) or Ok())
    alerts.sync(s, [alerts.Finding("maintenance", "r", u, "pesan", "Planner", "s") for u in ("DZ-91", "WL-89")], "maintenance")
    s.scalars(select(alerts.Alert).where(alerts.Alert.subject == "WL-89")).one().status = "ack"
    assert alerts.deliver(s) == 1 and alerts.deliver(s) == 0
    assert sent == ["[Planner] DZ-91: pesan"]


def test_resolved_count_skips_alerts_closed_by_people(s):
    alerts.sync(s, [alerts.Finding("maintenance", "r", u, "m", "SPV", "s") for u in ("A", "B")], "maintenance")
    s.scalars(select(alerts.Alert).where(alerts.Alert.subject == "A")).one().status = "closed"
    assert alerts.sync(s, [], "maintenance")["resolved"] == 1
