from datetime import date

import numpy as np
import pandas as pd
from conftest import key

from pbmm.core import db
from pbmm.maintenance import breakdown_model, cost_range, rbi
from pbmm.maintenance.tables import Breakdown, Budget, Cost, HourMeter, OilSample


def fill(s, amounts, year=2024):
    for m, v in enumerate(amounts, 1):
        s.add(Cost(unit="WL-82", month=date(year, m, 1), amount=v))
        s.add(Budget(unit="*", month=date(year, m, 1), amount=100))


def test_cost_range_sebagian_tahun_memakai_realisasi(s):
    fill(s, [100, 120, 80, 100, 110, 90, 100, 100])
    s.flush()
    r = cost_range.forecast(s, 2024)
    # Delapan bulan sudah pasti 800, empat bulan sisanya antara 80 dan 120.
    assert r["ready"] and not r["next_year"] and 800 + 4 * 80 <= r["p10"] < r["p50"] < r["p90"] <= 800 + 4 * 120
    assert r["actual"] == 800 and r["checks"] == []


def test_cost_range_menolak_data_sedikit(s):
    fill(s, [100, 100, 100])
    s.flush()
    assert "3 bulan" in cost_range.forecast(s, 2024)["reason"]
    assert not cost_range.forecast(s, 2030)["ready"]


def test_cost_range_setahun_penuh_diuji_mundur(s):
    fill(s, [100, 120, 80, 100, 110, 90, 100, 100, 95, 105, 100, 100])
    s.flush()
    r = cost_range.forecast(s, 2024)
    assert r["next_year"] and [c["month"] for c in r["checks"]] == [6, 7, 8, 9, 10, 11] and all(c["inside"] for c in r["checks"])
    assert 0 < r["over_budget"] < 1


def test_bayesian_menarik_unit_sedikit_data_ke_rata_rata():
    df = pd.DataFrame({
        "unit": ["A", "B", "C", "D"], "hours": [5000.0, 5000, 5000, 50], "count": [2, 20, 5, 1],
        "repairs": [2, 20, 5, 1], "down": [20.0, 200, 50, 10],
    })
    out = rbi.posterior(df, 250).set_index("unit")
    assert out.loc["B", "chance"] > out.loc["C", "chance"] > out.loc["A", "chance"]
    assert out.loc["D", "rate"] < 0.5 * 1 / 50  # satu breakdown dalam 50 jam belum berarti laju 1 per 50 jam
    assert out.loc["D", "high"] - out.loc["D", "low"] > out.loc["A", "high"] - out.loc["A", "low"]
    assert np.allclose(out["repair_h"], 10)


def test_evaluasi_memakai_periode_yang_belum_dilihat():
    r = rbi.evaluate(breakdown_model.synthetic(seed=1))
    assert r["status"] == "lolos" and r["model"] < min(r["rata_rata_armada"], r["hitungan_unit"])


def test_prioritas_tanpa_breakdown_tidak_mengarang_angka(web):
    with db.session() as s:
        s.add(OilSample(lab_no="1", unit="WL-82", component="HYDRAULIC", sampled=date(2026, 1, 1), lab_status="CRITICAL"))
    r = web.get("/api/priority", headers=key("planner")).json()
    assert r["test"]["status"] == "belum cukup" and r["units"][0]["unit"] == "WL-82" and r["units"][0]["chance"] is None
    assert web.get("/api/cost-range?year=2024", headers=key("planner")).json()["ready"] is False
    assert web.get("/api/priority").status_code == 401


def test_prioritas_terisi_setelah_ada_data(web):
    data = breakdown_model.synthetic(seed=1)
    with db.session() as s:
        for u in sorted(set(data["hm"]["unit"]) - {"WL-82"}):
            s.add(db.Unit(code=u, kind="x"))
        s.flush()
        for r in data["hm"].itertuples():
            s.add(HourMeter(unit=r.unit, day=r.day.date(), hm=r.hm))
        for r in data["bd"].itertuples():
            s.add(Breakdown(unit=r.unit, started=r.started.floor("s").to_pydatetime(), ended=r.ended.floor("s").to_pydatetime()))
    r = web.get("/api/priority", headers=key("planner")).json()
    loss = [u["loss_hours"] for u in r["units"]]
    assert len(loss) == 30 and loss == sorted(loss, reverse=True)
    assert all(u["low"] < u["chance"] < u["high"] and u["loss"] is None for u in r["units"])
