"""Tujuh kelompok aturan alert maintenance. Semua dihitung dengan rumus, bukan AI."""

from collections import defaultdict
from datetime import date, timedelta

from sqlalchemy import select
from sqlalchemy.orm import Session

from ..core import config
from ..core.alerts import Finding
from ..core.db import Unit
from . import importers, ps
from .tables import Cost, HmForecast, HourMeter, MaintenanceOrder, OilSample, PsPlan, PurchaseItem


def _f(rule: str, subject: str, message: str, source: str, ref: object = "") -> Finding:
    pic = config.load("maintenance")["pic"][rule]
    return Finding("maintenance", rule, subject, message, pic, source, str(ref))


def _num(v: float, digits: int = 0) -> str:
    """Angka dengan format Indonesia: titik untuk ribuan, koma untuk desimal."""
    return f"{v:,.{digits}f}".translate(str.maketrans(",.", ".,"))


def latest_hm(s: Session) -> dict[str, HourMeter]:
    out: dict[str, HourMeter] = {}
    for h in s.scalars(select(HourMeter).where(HourMeter.valid.is_(True)).order_by(HourMeter.day)):
        out[h.unit] = h
    return out


def hour_meter(s: Session, today: date) -> list[Finding]:
    limit = config.load("maintenance")["hour_meter"]["max_age_days"]
    last = latest_hm(s)
    codes = s.scalars(select(Unit.code).where(Unit.active.is_(True)).order_by(Unit.code)).all()
    out = []
    empty = [c for c in codes if c not in last]
    if empty:
        out.append(_f("hm_stale", "ARMADA", f"{len(empty)} unit belum punya hour meter aktual. Jadwal PS belum valid.", "Laporan HM"))
    for code in codes:
        if code in last and (age := (today - last[code].day).days) > limit:
            out.append(_f("hm_stale", code, f"Hour meter terakhir {age} hari lalu. Jadwal PS belum valid.", "Laporan HM"))
    recent = today - timedelta(days=30)
    for h in s.scalars(select(HourMeter).where(HourMeter.valid.is_(False), HourMeter.day >= recent)):
        out.append(_f("hm_invalid", h.unit, f"{h.note}. Kembalikan ke pengisi.", f"Laporan HM {h.day}", h.day))
    return out


def ps_due(s: Session, today: date) -> list[Finding]:
    rules = config.load("maintenance")["ps"]
    out = []
    for code, h in latest_hm(s).items():
        n = ps.next_service(h.hm)
        if (left := n.at_hm - h.hm) <= rules["due_soon_hours"]:
            out.append(_f("ps_due", code, f"PS {n.stage} jatuh tempo di HM {_num(n.at_hm)}, sisa {left:g} jam.", f"HM {h.day}", n.at_hm))
    soon = today + timedelta(days=rules["part_ready_days_before"])
    q = select(PsPlan).where(PsPlan.due.is_not(None), PsPlan.due <= soon, PsPlan.done.is_(None), PsPlan.parts_ready.is_(False))
    for p in s.scalars(q):
        out.append(_f("part_not_ready", p.unit, f"Part PS {p.stage} belum siap untuk tanggal {p.due}.", "Jadwal PS", p.id))
    return out


def ps_plan_gap(s: Session, today: date) -> list[Finding]:
    """PS yang seharusnya ada menurut kenaikan HM, tetapi tidak ada di rencana."""
    out = []
    for fc in s.scalars(select(HmForecast).where(HmForecast.year >= today.year)):
        lo, hi = date(fc.year, 1, 1), date(fc.year, 12, 31)
        plan = list(s.scalars(select(PsPlan).where(PsPlan.unit == fc.unit, PsPlan.month.between(lo, hi)).order_by(PsPlan.month)))
        missing = [f"PS {e.stage} di HM {_num(e.at_hm)}" for e in ps.match_plan(plan, fc.hm_start, fc.hm_per_month, fc.year)[1]]
        if missing:
            out.append(_f("ps_plan_gap", fc.unit, f"Belum ada di rencana {fc.year}: {', '.join(missing)}.", f"Draft PS {fc.year}", fc.year))
    return out


def oil_level(component: str, results: dict) -> tuple[str, list[str]]:
    """Status dari batas lab yang ada di config. Status lab tetap yang utama."""
    limits = config.load("maintenance")["oil"]["limits"].get(component, {})
    level, reasons = "NORMAL", []
    for key, (caution, critical) in limits.items():
        v = results.get(key)
        if v is None or v < caution:
            continue
        hit = "CRITICAL" if v >= critical else "CAUTION"
        reasons.append(f"{key.upper()} {v:g} {hit.lower()}")
        level = "CRITICAL" if "CRITICAL" in (hit, level) else "CAUTION"
    return level, reasons


def oil(s: Session, today: date) -> list[Finding]:
    rules = config.load("maintenance")["oil"]
    latest: dict[tuple, OilSample] = {}
    for o in s.scalars(select(OilSample).order_by(OilSample.sampled)):
        latest[(o.unit, o.component)] = o
    out = []
    for o in latest.values():
        calc, reasons = oil_level(o.component, o.results)
        status = max(o.lab_status, calc, key=["NORMAL", "CAUTION", "CRITICAL"].index)
        if status != "NORMAL":
            detail = f" ({', '.join(reasons)})" if reasons else ""
            msg = f"Oli {o.component.lower()} {status}{detail}. Usulkan MO dan resampling {rules['resample_hours']} jam berikutnya."
            out.append(_f("oil_abnormal", o.unit, msg, f"Lab {o.lab_no}", o.lab_no))
        arrived = o.received or today
        if (days := (arrived - o.sampled).days) > rules["max_days_to_lab"]:
            out.append(_f("oil_slow", o.unit, f"Sampel oli {days} hari sampai ke lab.", f"Lab {o.lab_no}", o.lab_no))
    return out


def repeat_failure(s: Session, today: date) -> list[Finding]:
    since = today - timedelta(days=config.load("maintenance")["repeat_failure"]["window_days"])
    groups = defaultdict(list)
    q = select(MaintenanceOrder).where(MaintenanceOrder.kind == "CM", MaintenanceOrder.created >= since)
    for m in s.scalars(q.order_by(MaintenanceOrder.created)):
        if m.failure_code:
            groups[(m.unit, m.component, m.failure_code)].append(m)
    return [
        _f("repeat_failure", u, f"{comp or 'Komponen'} rusak {len(ms)} kali dengan kode {code}. RCA sebelum MO ditutup.",
           "MO " + ", ".join(m.mo_no for m in ms), ms[-1].mo_no)
        for (u, comp, code), ms in groups.items() if len(ms) > 1
    ]


def budget(s: Session, today: date) -> list[Finding]:
    """Kumulatif realisasi dibanding kumulatif budget sampai bulan terakhir yang punya data biaya."""
    last = s.scalars(select(Cost.month).where(Cost.month <= today).order_by(Cost.month.desc())).first()
    if last is None:
        return []
    limit = config.load("maintenance")["budget"]["over_threshold"]
    actual, plan = importers.costs_by_month(s, last.year)
    out = []
    for unit in sorted(plan):
        b = sum(v for m, v in plan[unit].items() if m <= last.month)
        a = sum(v for m, v in actual[unit].items() if m <= last.month)
        if b > 0 and a / b - 1 > limit:
            name = "ARMADA" if unit == importers.ALL_UNITS else unit
            msg = f"Realisasi Rp {_num(a / 1e6, 1)} juta, {a / b - 1:.0%} di atas budget kumulatif Rp {_num(b / 1e6, 1)} juta."
            out.append(_f("over_budget", name, msg, f"Biaya sampai {last:%m-%Y}", f"{last:%Y-%m}"))
    return out


def purchase_plan(s: Session, today: date) -> list[Finding]:
    limit = config.load("maintenance")["purchase_plan"]["max_share_of_total"]
    years = defaultdict(list)
    for p in s.scalars(select(PurchaseItem).where(PurchaseItem.year >= today.year)):
        years[p.year].append(p)
    out = []
    for year, items in years.items():
        total = sum(p.qty * p.price_usd for p in items)
        for p in items:
            value = p.qty * p.price_usd
            if total and value / total > limit:
                msg = f"{p.name}: {p.qty:g} {p.uom} x USD {_num(p.price_usd, 2)} = {value / total:.0%} dari total APP {year}. Cek satuan harganya."
                out.append(_f("price_outlier", "APP", msg, f"APP {year} baris {p.line}", f"{year}-{p.line}"))
    return out


ALL = (hour_meter, ps_due, ps_plan_gap, oil, repeat_failure, budget, purchase_plan)


def findings(s: Session, today: date) -> list[Finding]:
    return [f for rule in ALL for f in rule(s, today)]
