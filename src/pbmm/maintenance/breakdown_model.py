"""Model machine learning: peluang breakdown tiap unit dalam 30 hari ke depan.

Model hanya mengurutkan unit yang perlu diperiksa lebih dulu. Alert dan jadwal PS tetap dari rumus.
Model tidak disimpan sebagai siap pakai kalau datanya kurang atau hasilnya kalah dari pembanding sederhana.
"""

import json
from datetime import date, timedelta
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
from sklearn.ensemble import HistGradientBoostingClassifier
from sklearn.impute import SimpleImputer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import average_precision_score, brier_score_loss
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler
from sqlalchemy import select
from sqlalchemy.orm import Session

from .tables import Breakdown, HourMeter, OilSample, PsPlan

HORIZON = 30
MIN_EVENTS = 50
MIN_DAYS = 365
FEATURES = [
    "hm", "hm_30d", "days_since_breakdown", "breakdowns_90d", "breakdowns_365d", "downtime_90d_h",
    "hours_since_ps", "oil_level", "is_dozer",
]


def frames(s: Session) -> dict[str, pd.DataFrame]:
    """Ambil data dari database dalam bentuk tabel sederhana."""
    hm = [(h.unit, h.day, h.hm) for h in s.scalars(select(HourMeter).where(HourMeter.valid.is_(True)))]
    bd = [(b.unit, b.started, b.ended) for b in s.scalars(select(Breakdown))]
    ps = [(p.unit, p.done) for p in s.scalars(select(PsPlan).where(PsPlan.done.is_not(None)))]
    oil = [(o.unit, o.reported or o.received or o.sampled, o.lab_status) for o in s.scalars(select(OilSample))]
    out = {
        "hm": pd.DataFrame(hm, columns=["unit", "day", "hm"]),
        "bd": pd.DataFrame(bd, columns=["unit", "started", "ended"]),
        "ps": pd.DataFrame(ps, columns=["unit", "day"]),
        "oil": pd.DataFrame(oil, columns=["unit", "day", "status"]),
    }
    for df in out.values():
        for col in ("day", "started", "ended"):
            if col in df:
                df[col] = pd.to_datetime(df[col])
    return out


def features(data: dict[str, pd.DataFrame], days: list[date]) -> pd.DataFrame:
    """Satu baris per unit per tanggal. Hanya memakai data yang sudah diketahui sebelum tanggal itu."""
    level = {"NORMAL": 0, "CAUTION": 1, "CRITICAL": 2}
    rows = []
    for unit, hm in data["hm"].sort_values("day").groupby("unit"):
        bd = data["bd"][data["bd"]["unit"] == unit]
        ps = data["ps"][data["ps"]["unit"] == unit]
        oil = data["oil"][data["oil"]["unit"] == unit].sort_values("day")
        t, v = hm["day"].to_numpy(), hm["hm"].to_numpy(float)

        axis = pd.DatetimeIndex(t).as_unit("ns").asi8

        for d in days:
            now = pd.Timestamp(d)
            if hm["day"].iloc[0] > now:
                continue
            past = bd[bd["started"] < now]
            known = hm[hm["day"] <= now]
            current = float(known["hm"].iloc[-1])
            prior = known[known["day"] <= now - pd.Timedelta(days=30)]
            in90 = past[past["started"] >= now - pd.Timedelta(days=90)]
            done = ps[ps["day"] <= now]
            seen = oil[oil["day"] <= now]
            rows.append({
                "unit": unit,
                "day": now,
                "hm": current,
                "hm_30d": current - float(prior["hm"].iloc[-1]) if len(prior) else np.nan,
                "days_since_breakdown": (now - past["started"].max()).days if len(past) else np.nan,
                "breakdowns_90d": len(in90),
                "breakdowns_365d": int((past["started"] >= now - pd.Timedelta(days=365)).sum()),
                "downtime_90d_h": (in90["ended"].fillna(now).clip(upper=now) - in90["started"]).dt.total_seconds().sum() / 3600,
                "hours_since_ps": current - float(np.interp(done["day"].max().as_unit("ns").value, axis, v)) if len(done) else np.nan,
                "oil_level": level.get(seen["status"].iloc[-1], np.nan) if len(seen) else np.nan,
                "is_dozer": int(unit.startswith("DZ")),
                "label": int(((bd["started"] >= now) & (bd["started"] < now + pd.Timedelta(days=HORIZON))).any()),
            })
    return pd.DataFrame(rows)


def train(data: dict[str, pd.DataFrame], out: Path, data_source: str) -> dict:
    """Latih dengan pembagian waktu: 60% awal latih, 20% validasi, 20% akhir uji."""
    first, last = data["hm"]["day"].min(), data["hm"]["day"].max()
    span = 0 if pd.isna(first) else (last - first).days
    if len(data["bd"]) < MIN_EVENTS or span < MIN_DAYS:
        raise ValueError(
            f"Data belum cukup: {len(data['bd'])} breakdown dalam {span} hari. "
            f"Minimal {MIN_EVENTS} breakdown dan {MIN_DAYS} hari."
        )
    end = last - pd.Timedelta(days=HORIZON)  # 30 hari terakhir belum punya label lengkap
    days = [d.date() for d in pd.date_range(first + pd.Timedelta(days=90), end, freq="14D")]
    df = features(data, days)
    cut1, cut2 = days[int(len(days) * 0.6)], days[int(len(days) * 0.8)]
    gap = timedelta(days=HORIZON)  # jeda supaya label latih tidak menyentuh periode berikutnya
    part = {
        "train": df[df["day"] < pd.Timestamp(cut1 - gap)],
        "val": df[(df["day"] >= pd.Timestamp(cut1)) & (df["day"] < pd.Timestamp(cut2 - gap))],
        "test": df[df["day"] >= pd.Timestamp(cut2)],
    }
    for name, p in part.items():
        if p["label"].nunique() < 2:
            raise ValueError(f"Bagian {name} hanya punya satu jenis label. Tambah data.")

    # Regresi logistik ikut dicoba karena data satu armada tergolong kecil. Pemenang dipilih dari validasi.
    candidates = [
        ({"model": "logistic", "alpha": al}, make_pipeline(
            SimpleImputer(strategy="median", keep_empty_features=True), StandardScaler(), LogisticRegression(alpha=al, max_iter=1000)
        ))
        for al in (100.0, 10.0, 1.0)
    ] + [
        ({"model": "gradient_boosting", "max_leaf_nodes": leaf, "l2_regularization": l2}, HistGradientBoostingClassifier(
            max_leaf_nodes=leaf, l2_regularization=l2, learning_rate=0.05, max_iter=150, min_samples_leaf=20, random_state=0
        ))
        for leaf in (4, 8) for l2 in (1.0, 10.0)
    ]
    best = None
    for params, m in candidates:
        m.fit(part["train"][FEATURES], part["train"]["label"])
        score = average_precision_score(part["val"]["label"], m.predict_proba(part["val"][FEATURES])[:, 1])
        if best is None or score > best[0]:
            best = (score, m, params)
    _, model, params = best
    test = part["test"]
    p = model.predict_proba(test[FEATURES])[:, 1]
    base = test["breakdowns_365d"].to_numpy(float)  # pembanding: unit yang paling sering rusak setahun terakhir
    rate = float(part["train"]["label"].mean())
    report = {
        "data_source": data_source,
        "periode_uji": [str(test["day"].min().date()), str(test["day"].max().date())],
        "baris": {k: len(v) for k, v in part.items()},
        "proporsi_breakdown_uji": round(float(test["label"].mean()), 4),
        "average_precision_model": round(float(average_precision_score(test["label"], p)), 4),
        "average_precision_pembanding": round(float(average_precision_score(test["label"], base)), 4),
        "brier_model": round(float(brier_score_loss(test["label"], p)), 4),
        "brier_pembanding": round(float(brier_score_loss(test["label"], np.full(len(test), rate))), 4),
        "parameter": params,
    }
    report["lolos"] = bool(
        report["average_precision_model"] > report["average_precision_pembanding"]
        and report["brier_model"] < report["brier_pembanding"]
    )
    out.mkdir(parents=True, exist_ok=True)
    joblib.dump({"model": model, "features": FEATURES, "report": report}, out / "breakdown.joblib")
    (out / "breakdown_report.json").write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")
    return report


def predict(s: Session, model_path: Path, today: date) -> list[dict]:
    """Urutan unit berdasarkan peluang breakdown. joblib hanya boleh dibuka dari folder model internal."""
    saved = joblib.load(model_path)
    if not saved["report"]["lolos"] or saved["report"]["data_source"] != "pbmm":
        raise ValueError("Model belum lolos uji dengan data PBMM, jadi tidak boleh dipakai.")
    df = features(frames(s), [today])
    if df.empty:
        return []
    df["risk"] = saved["model"].predict_proba(df[saved["features"]])[:, 1]
    return df.sort_values("risk", ascending=False)[["unit", "risk"]].to_dict("records")


def synthetic(seed: int = 0, n_units: int = 30, days: int = 1095) -> dict[str, pd.DataFrame]:
    """Data buatan untuk menguji alur pelatihan. Bukan gambaran kondisi unit nyata."""
    rng = np.random.default_rng(seed)
    start = pd.Timestamp("2024-01-01")
    hm_rows, bd, ps, oil = [], [], [], []
    for i in range(n_units):
        unit = f"DZ-{i + 51}" if i < 20 else f"WL-{i + 31}"
        hm, frailty, since_ps, sick = float(rng.uniform(2000, 10000)), rng.lognormal(0, 0.7), 0.0, 0
        rate = rng.uniform(1.5, 5)
        for d in range(days):
            day = start + pd.Timedelta(days=d)
            use = max(0.0, rng.normal(rate, 1))
            hm, since_ps = hm + use, since_ps + use
            if d % 7 == 0:
                hm_rows.append((unit, day, round(hm, 1)))
            if since_ps > 250 * rng.uniform(0.9, 1.5):
                ps.append((unit, day))
                since_ps = 0.0
                sick = int(rng.choice([0, 1, 2], p=[0.75, 0.17, 0.08]))
                oil.append((unit, day + pd.Timedelta(days=10), ["NORMAL", "CAUTION", "CRITICAL"][sick]))
            if rng.random() < 0.004 * frailty * (1 + 1.5 * sick) * (1 + max(0, since_ps - 250) / 100):
                bd.append((unit, day + pd.Timedelta(hours=8), day + pd.Timedelta(hours=8 + rng.exponential(20))))
    return {
        "hm": pd.DataFrame(hm_rows, columns=["unit", "day", "hm"]),
        "bd": pd.DataFrame(bd, columns=["unit", "started", "ended"]),
        "ps": pd.DataFrame(ps, columns=["unit", "day"]),
        "oil": pd.DataFrame(oil, columns=["unit", "day", "status"]),
    }
