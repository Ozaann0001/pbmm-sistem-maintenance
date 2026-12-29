from datetime import date, datetime, timedelta

import openpyxl
import pytest
from sqlalchemy import select

from pbmm.core import alerts, db, units
from pbmm.core.db import Alert, Unit
from pbmm.maintenance import breakdown_model, importers, kpi, ps, rules
from pbmm.maintenance.tables import Breakdown, Budget, Cost, HmForecast, HourMeter, MaintenanceOrder, OilSample, PsPlan, PurchaseItem


@pytest.mark.parametrize("text,code", [
    ("Dozer DZ 08", "DZ-08"), ("DZ008", "DZ-08"), ("Wheel loader WL 06 (eks sewa)", "WL-06"), ("dz-8", "DZ-08"),
    ("FT001", None), (None, None), ("DZ 1234", None),
])
def test_unit_code(text, code):
    assert units.normalize(text) == code


@pytest.mark.parametrize("hm,at,stage", [(5090, 5250, 250), (5499, 5500, 500), (9500, 9750, 250), (9999.9, 10000, 2000), (8750, 9000, 1000)])
def test_next_service(hm, at, stage):
    assert ps.next_service(hm) == ps.Service(at, stage)


def test_expected_services_follow_hour_meter():
    # WL 89: 5.090 sampai 6.190 jam melewati empat batas PS.
    got = [(x.at_hm, x.stage) for x in ps.expected_services(5090, 100, 2027)]
    assert got == [(5250, 250), (5500, 500), (5750, 250), (6000, 2000)]


def test_plan_gap_only_reports_missing(s, today):
    s.add(HmForecast(unit="WL-89", year=2027, hm_start=5090, hm_per_month=100))
    s.add_all([PsPlan(unit="WL-89", month=date(2027, 3, 1), stage=250), PsPlan(unit="WL-89", month=date(2027, 6, 1), stage=500)])
    s.add(HmForecast(unit="DZ-91", year=2027, hm_start=3640, hm_per_month=50))
    s.add_all([PsPlan(unit="DZ-91", month=date(2027, 3, 1), stage=250), PsPlan(unit="DZ-91", month=date(2027, 9, 1), stage=2000)])
    s.flush()
    found = rules.ps_plan_gap(s, today)
    assert [f.subject for f in found] == ["WL-89"]
    assert "PS 250 di HM 5.750, PS 2000 di HM 6.000" in found[0].message


def test_hour_meter_rejects_impossible_values(s):
    importers.add_hour_meter(s, "DZ-91", date(2026, 12, 1), 9000)
    assert importers.add_hour_meter(s, "DZ-91", date(2026, 12, 8), 8900).note.startswith("HM turun")
    assert importers.add_hour_meter(s, "DZ-91", date(2026, 12, 9), 9500).note.startswith("HM naik")
    # Nilai yang ditolak tidak menjadi pembanding berikutnya.
    assert importers.add_hour_meter(s, "DZ-91", date(2026, 12, 10), 9050).valid
    # Data susulan harus tetap di bawah HM sesudahnya.
    assert not importers.add_hour_meter(s, "DZ-91", date(2026, 12, 5), 9060).valid


def test_hm_stale_and_due(s, today):
    importers.add_hour_meter(s, "DZ-91", today - timedelta(days=8), 9710)
    importers.add_hour_meter(s, "WL-89", today - timedelta(days=7), 7100)
    found = {(f.rule, f.subject) for f in rules.hour_meter(s, today) + rules.ps_due(s, today)}
    assert found == {("hm_stale", "DZ-91"), ("hm_stale", "ARMADA"), ("ps_due", "DZ-91")}


def test_part_not_ready(s, today):
    s.add_all([
        PsPlan(unit="DZ-91", month=date(2026, 12, 1), stage=250, due=today + timedelta(days=2)),
        PsPlan(unit="WL-89", month=date(2026, 12, 1), stage=250, due=today + timedelta(days=3)),
        PsPlan(unit="WL-82", month=date(2026, 12, 1), stage=250, due=today, parts_ready=True),
    ])
    s.flush()
    assert [f.subject for f in rules.ps_due(s, today)] == ["DZ-91"]


def test_oil_uses_worst_of_lab_and_limits(s, today):
    s.add(OilSample(lab_no="A", unit="WL-82", component="HYDRAULIC", sampled=date(2026, 6, 15), received=date(2026, 8, 7),
                    lab_status="NORMAL", results={"cu": 95, "fe": 40}))
    s.flush()
    abnormal, slow = rules.oil(s, today)
    assert "CRITICAL (FE 40 caution, CU 95 critical)" in abnormal.message
    assert "53 hari" in slow.message


def test_oil_latest_sample_wins(s, today):
    for lab, day, status in (("A", date(2026, 5, 1), "CRITICAL"), ("B", date(2026, 7, 1), "NORMAL")):
        s.add(OilSample(lab_no=lab, unit="WL-82", component="ENGINE", sampled=day, received=day, lab_status=status, results={}))
    s.flush()
    assert rules.oil(s, today) == []


def test_repeat_failure_needs_same_code(s, today):
    for no, code in (("1", "HOSE"), ("2", "HOSE"), ("3", "SEAL")):
        s.add(MaintenanceOrder(mo_no=no, unit="DZ-91", kind="CM", component="Hydraulic", failure_code=code, created=today))
    s.add(MaintenanceOrder(mo_no="0", unit="DZ-91", kind="CM", component="Hydraulic", failure_code="SEAL", created=today - timedelta(days=181)))
    s.flush()
    found = rules.repeat_failure(s, today)
    assert len(found) == 1 and "2 kali" in found[0].message


def test_budget_compares_cumulative_to_last_month_with_cost(s):
    for m, actual in ((1, 90), (2, 142)):
        s.add(Cost(unit="DZ-91", month=date(2026, m, 1), amount=actual))
    for m in range(1, 13):
        s.add(Budget(unit="DZ-91", month=date(2026, m, 1), amount=100))
        s.add(Budget(unit="*", month=date(2026, m, 1), amount=200))
    s.flush()
    found = rules.budget(s, date(2026, 6, 1))
    assert [(f.subject, "16%" in f.message) for f in found] == [("DZ-91", True)]


def test_price_outlier(s, today):
    s.add_all([PurchaseItem(year=2026, line=i, item_id="x", name=f"Item {i}", qty=1, uom="EA", price_usd=10) for i in range(10)])
    s.add(PurchaseItem(year=2026, line=99, item_id="oil", name="AXLE OIL", qty=200, uom="L", price_usd=1))
    s.flush()
    assert [f.ref for f in rules.purchase_plan(s, today)] == ["2026-99"]


def test_kpi_overlap_counted_once_and_missing_is_none(s):
    a, b = date(2026, 11, 1), date(2026, 11, 30)
    assert kpi.by_unit(s, a, b)[0]["pa"] is None
    s.add_all([
        Breakdown(unit="DZ-91", component="Engine", started=datetime(2026, 11, 1), ended=datetime(2026, 11, 3)),
        Breakdown(unit="DZ-91", component="Hose", started=datetime(2026, 11, 2), ended=datetime(2026, 11, 4)),
    ])
    s.add_all([HourMeter(unit="DZ-91", day=a, hm=100), HourMeter(unit="DZ-91", day=b, hm=300)])
    s.flush()
    r = kpi.by_unit(s, a, b)[0]
    assert r["pa"] == pytest.approx(0.9) and r["mtbf_hours"] == 100 and r["mttr_hours"] == 48


def test_alert_lifecycle(s):
    f = alerts.Finding("maintenance", "r", "DZ-91", "pesan", "Planner", "sumber")
    assert alerts.sync(s, [f, f], "maintenance") == {"new": 1, "resolved": 0}
    a = s.scalars(select(Alert)).one()
    a.status, a.note = "closed", "sudah dicek"
    assert alerts.sync(s, [f], "maintenance")["new"] == 0  # ditutup orang, masalah masih sama
    alerts.sync(s, [], "maintenance")
    assert a.note == "sudah dicek"
    assert alerts.sync(s, [f], "maintenance")["new"] == 1  # muncul lagi setelah hilang


def test_failed_webhook_is_retried(s, monkeypatch):
    monkeypatch.setenv("ALERT_WEBHOOK_URL", "http://127.0.0.1:9/hook")
    alerts.sync(s, [alerts.Finding("maintenance", "r", "x", "m", "SPV", "s")], "maintenance")
    assert alerts.deliver(s) == 0 and s.scalars(select(Alert)).one().sent is False


def test_import_csv_aliases_and_rejects(s, tmp_path):
    f = tmp_path / "hm.csv"
    f.write_text("Equipment;Tanggal;Counter reading\nDZ 91;08/12/2026;9100\nDZ 91;01/12/2026;9000\nDZ 99;01/12/2026;5\nWL 89;32/12/2026;7\n")
    r = importers.table(s, "hour_meter", f)
    assert r.saved == 2 and len(r.rejected) == 2
    assert rules.latest_hm(s)["DZ-91"].day == date(2026, 12, 8)  # hari lebih dulu, bukan bulan


def test_import_missing_column(s, tmp_path):
    f = tmp_path / "x.csv"
    f.write_text("unit,hm\nDZ 91,1\n")
    with pytest.raises(ValueError, match="day"):
        importers.table(s, "hour_meter", f)


def test_import_is_repeatable(s, tmp_path):
    f = tmp_path / "c.csv"
    f.write_text("unit,month,amount\nDZ 91,2026-01-15,100\n")
    importers.table(s, "cost", f)
    importers.table(s, "cost", f)
    assert [c.amount for c in s.scalars(select(Cost))] == [100]


def test_draft_ps_marks_missing_units_inactive(s, tmp_path):
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "Sheet2"
    ws.append(["Unit", "Location", "Hm Sep", "Plan", "HM / Bln"])
    ws.append(["Dozer DZ 91 ", "Area B", 100, 200, 50, "PS250", None, "PS500"])
    for m in ("D39PX", "WA200", "WA150"):
        wb.create_sheet(m).append(["P-1", None, 1, "PS 250"])
    wb.save(tmp_path / "d.xlsx")
    assert importers.draft_ps(s, tmp_path / "d.xlsx", 2027).saved == 2
    assert {u.code: u.active for u in s.scalars(select(Unit))} == {"DZ-91": True, "WL-89": False, "WL-82": False}


def test_breakdown_model_refuses_small_data(s, tmp_path):
    with pytest.raises(ValueError, match="Data belum cukup"):
        breakdown_model.train(breakdown_model.frames(s), tmp_path, "pbmm")


def test_breakdown_features_do_not_see_the_future():
    data = breakdown_model.synthetic(n_units=2, days=200)
    day = date(2024, 5, 1)
    before = breakdown_model.features(data, [day]).drop(columns="label")
    cut = {k: v[v["started" if k == "bd" else "day"] <= str(day)] for k, v in data.items()}
    after = breakdown_model.features(cut, [day]).drop(columns="label")
    assert before.equals(after)


def test_database_reset_is_isolated():
    with db.session() as s2:
        assert s2.scalars(select(Unit)).all() == []
