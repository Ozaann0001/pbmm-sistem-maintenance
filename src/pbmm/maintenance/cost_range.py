"""Monte Carlo untuk cost range: biaya maintenance setahun ditulis sebagai rentang P10 sampai P90.

Setiap simulasi mengisi bulan yang belum terjadi dengan bulan nyata yang diambil acak dari data. Biaya
semua unit di bulan itu ikut terambil bersama, jadi bulan mahal tetap mahal untuk semua unit.
Tidak ada angka karangan: semua nilai berasal dari biaya yang di-import.
"""

import numpy as np
from sqlalchemy.orm import Session

from ..core import config
from .importers import ALL_UNITS, costs_by_month


def simulate(months: np.ndarray, runs: int, seed: int = 0) -> np.ndarray:
    """Total setahun untuk tiap simulasi. `months` berisi biaya total bulan yang sudah lewat.

    Kalau 12 bulan sudah lengkap, yang disimulasikan adalah setahun penuh berikutnya dengan pola yang sama.
    """
    rng = np.random.default_rng(seed)
    known = months.sum() if len(months) < 12 else 0.0
    left = 12 - len(months) if len(months) < 12 else 12
    return known + rng.choice(months, (runs, left)).sum(1)


def _range(total: np.ndarray) -> dict:
    p10, p50, p90 = np.percentile(total, [10, 50, 90])
    return {"p10": float(p10), "p50": float(p50), "p90": float(p90)}


def forecast(s: Session, year: int) -> dict:
    cfg = config.load("maintenance")["cost_range"]
    actual, plan = costs_by_month(s, year)
    last = max((m for m, v in actual[ALL_UNITS].items() if v), default=0)
    months = np.array([actual[ALL_UNITS].get(m, 0.0) for m in range(1, last + 1)])
    if last < cfg["min_months"]:
        return {"ready": False, "reason": f"Baru ada biaya {last} bulan. Cost range dihitung mulai {cfg['min_months']} bulan."}
    total = simulate(months, cfg["runs"])
    budget = sum(plan[ALL_UNITS].values()) or None
    checks = []
    if last == 12:
        # Uji mundur: pura-pura baru sampai bulan k, lalu lihat apakah realisasi setahun masuk rentang.
        for k in range(cfg["min_months"], 12):
            r = _range(simulate(months[:k], cfg["runs"]))
            checks.append({"month": k, **r, "inside": bool(r["p10"] <= months.sum() <= r["p90"])})
    return {
        "ready": True, "year": year, "months": last, "next_year": last == 12, "runs": cfg["runs"], **_range(total),
        "actual": float(months.sum()), "budget": budget,
        "over_budget": float((total > budget).mean()) if budget else None, "checks": checks,
    }
