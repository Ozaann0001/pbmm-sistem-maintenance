"""Risk based inspection: laju breakdown Bayesian per unit, lalu urutan menurut loss-opportunity.

Laju breakdown per jam kerja memakai model Gamma-Poisson. Unit dengan sedikit data ditarik ke rata-rata
armada, dan makin banyak datanya makin mengikuti catatannya sendiri. Risiko = perkiraan breakdown sampai
PS berikutnya x lama perbaikan x kerugian per jam. Alert dan jadwal PS tetap dari rumus di rules.py.
"""

from math import lgamma, log

import numpy as np
import pandas as pd
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..core import config
from .breakdown_model import frames
from .tables import OilSample, PsPlan

SHAPES = np.array([0.5, 1, 2, 4, 8, 16, 32])  # makin besar, makin mirip antar unit


def exposure(data: dict[str, pd.DataFrame], start=None, end=None) -> pd.DataFrame:
    """Jam kerja, jumlah breakdown, dan jam downtime per unit pada periode yang punya hour meter."""
    rows = []
    for unit, hm in data["hm"].sort_values("day").groupby("unit"):
        if start is not None:
            hm = hm[hm["day"] >= start]
        if end is not None:
            hm = hm[hm["day"] < end]
        if len(hm) < 2:
            continue
        a, b = hm["day"].iloc[0], hm["day"].iloc[-1]
        bd = data["bd"][data["bd"]["unit"] == unit]
        bd = bd[(bd["started"] >= a) & (bd["started"] < b + pd.Timedelta(days=1))]
        fixed = bd[bd["ended"].notna()]
        rows.append({
            "unit": unit, "hours": float(hm["hm"].iloc[-1] - hm["hm"].iloc[0]), "count": len(bd), "repairs": len(fixed),
            "down": (fixed["ended"] - fixed["started"]).dt.total_seconds().sum() / 3600,
        })
    df = pd.DataFrame(rows, columns=["unit", "hours", "count", "repairs", "down"])
    return df[df["hours"] > 0].reset_index(drop=True)


def prior(df: pd.DataFrame) -> tuple[float, float]:
    """(shape, rate) dari seluruh armada. Shape dipilih dari likelihood Gamma-Poisson."""
    mean = (df["count"].sum() + 0.5) / df["hours"].sum()

    def score(a: float) -> float:
        b = a / mean
        return sum(
            lgamma(a + n) - lgamma(a) + a * log(b / (b + h)) + (n * log(h / (b + h)) if n else 0)
            for n, h in zip(df["count"], df["hours"], strict=True)
        )

    shape = float(max(SHAPES, key=score))
    return shape, shape / mean


def posterior(df: pd.DataFrame, horizon: float, seed: int = 0) -> pd.DataFrame:
    """Peluang breakdown dalam `horizon` jam kerja, dengan rentang 80%."""
    a, b = prior(df)
    rng = np.random.default_rng(seed)
    out = df.copy()
    shape, rate = a + df["count"].to_numpy(float), b + df["hours"].to_numpy(float)
    draws = 1 - np.exp(-rng.gamma(shape, 1 / rate, (4000, len(df))) * horizon)
    out["rate"] = shape / rate
    out["chance"] = 1 - (rate / (rate + horizon)) ** shape
    out["low"], out["high"] = np.percentile(draws, [10, 90], axis=0)
    fleet = df["down"].sum() / max(df["repairs"].sum(), 1)
    out["repair_h"] = (df["down"] + 5 * fleet) / (df["repairs"] + 5)  # lama perbaikan juga ditarik ke rata-rata armada
    out["loss_h"] = out["rate"] * horizon * out["repair_h"]
    return out


def evaluate(data: dict[str, pd.DataFrame]) -> dict:
    """Hitung dari 70% waktu awal, uji pada 30% akhir. Pembandingnya rata-rata armada dan hitungan unit sendiri."""
    cfg = config.load("maintenance")["rbi"]
    n, days = len(data["bd"]), data["hm"]["day"]
    span = 0 if days.empty else (days.max() - days.min()).days
    if n < cfg["min_breakdowns"] or span < cfg["min_days"]:
        return {"status": "belum cukup", "breakdowns": n, "days": span}
    cut = days.min() + (days.max() - days.min()) * 0.7
    past, later = exposure(data, end=cut), exposure(data, start=cut)
    df = posterior(past, 1).merge(later[["unit", "hours", "count"]], on="unit", suffixes=("", "_uji"))

    def loss(rate) -> float:
        mu = np.maximum(np.asarray(rate, float), 1e-6) * df["hours_uji"]
        return float((mu - df["count_uji"] * np.log(mu)).mean())

    model = loss(df["rate"])
    fleet = loss(np.full(len(df), past["count"].sum() / past["hours"].sum()))
    own = loss(df["count"] / df["hours"])
    return {
        "status": "lolos" if model < min(fleet, own) else "tidak lolos", "breakdowns": n, "days": span,
        "model": round(model, 4), "rata_rata_armada": round(fleet, 4), "hitungan_unit": round(own, 4),
    }


def ranking(s: Session) -> dict:
    """Daftar unit untuk halaman Prioritas. Angka risiko hanya keluar kalau model lolos uji."""
    cfg = config.load("maintenance")["rbi"]
    data = frames(s)
    test = evaluate(data)
    risk = {}
    if test["status"] == "lolos":
        risk = posterior(exposure(data), cfg["horizon_hours"]).set_index("unit").to_dict("index")
    oil = {o.unit: o for o in s.scalars(select(OilSample).order_by(OilSample.sampled))}
    plan: dict[str, PsPlan] = {}
    for p in s.scalars(select(PsPlan).where(PsPlan.done.is_(None)).order_by(PsPlan.month, PsPlan.id)):
        plan.setdefault(p.unit, p)
    price = cfg["loss_per_hour"]
    rows = []
    for unit in sorted(set(risk) | set(plan) | {u for u, o in oil.items() if o.lab_status != "NORMAL"}):
        r, o, p = risk.get(unit), oil.get(unit), plan.get(unit)
        rows.append({
            "unit": unit, "oil": o.lab_status if o else None, "oil_day": o.sampled if o else None,
            "chance": r and r["chance"], "low": r and r["low"], "high": r and r["high"], "loss_hours": r and r["loss_h"],
            "loss": r["loss_h"] * price if r and price else None,
            "next_ps": p.stage if p else None, "next_ps_month": p.month if p else None, "parts_ready": p.parts_ready if p else None,
        })
    # Oli CRITICAL adalah kondisi nyata, jadi selalu di atas perkiraan model.
    rows.sort(key=lambda x: (x["oil"] != "CRITICAL", -(x["loss_hours"] or 0), x["next_ps_month"] is None, x["next_ps_month"], x["unit"]))
    return {
        "test": test, "horizon_hours": cfg["horizon_hours"], "loss_per_hour": price, "units": rows,
        "min_breakdowns": cfg["min_breakdowns"], "min_days": cfg["min_days"],
    }
