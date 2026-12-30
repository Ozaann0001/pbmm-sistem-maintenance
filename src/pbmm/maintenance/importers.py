"""Import file PBMM. Semua fungsi aman dijalankan ulang dan mengembalikan jumlah baris."""

import math
from collections import defaultdict
from dataclasses import dataclass, field
from datetime import date, datetime
from pathlib import Path

import openpyxl
import pandas as pd
from sqlalchemy import delete, select, update
from sqlalchemy.orm import Session

from ..core import config, db, units
from ..core.db import Unit
from .tables import Breakdown, Budget, Cost, HmForecast, HourMeter, MaintenanceOrder, OilSample, PsPart, PsPlan, PurchaseItem

ALL_UNITS = "*"
OIL_FIELDS = ("fe", "cu", "al", "pb", "si", "pq", "water", "tan")


@dataclass
class Result:
    saved: int = 0
    rejected: list[str] = field(default_factory=list)


def _workbook(path: Path):
    return openpyxl.load_workbook(path, data_only=True, read_only=True)


def _ensure_unit(s: Session, code: str) -> None:
    """Unit yang tidak ada di Draft PS dicatat sebagai tidak aktif, tetapi riwayat biayanya tetap tersimpan."""
    if s.get(Unit, code) is None:
        has_plan = s.scalars(select(HmForecast.unit)).first() is not None
        s.add(Unit(code=code, kind=units.kind(code), active=not has_plan))
        s.flush()


def draft_ps(s: Session, path: Path, year: int) -> Result:
    """Draft PS: daftar unit, HM awal tahun, jadwal per bulan, dan daftar part per model.

    Tahun diberikan lewat argumen, karena header tanggal di file belum tentu tahun yang sama.
    """
    wb = _workbook(path)
    out = Result()
    s.execute(delete(PsPlan).where(PsPlan.month.between(date(year, 1, 1), date(year, 12, 31))))
    s.execute(update(Unit).values(active=False))
    s.expire_all()
    for row in wb["Sheet2"].iter_rows(min_row=2, max_col=17, values_only=True):
        code = units.normalize(row[0])
        if code is None:
            continue
        _ensure_unit(s, code)
        unit = s.get(Unit, code)
        unit.location, unit.active = str(row[1]).strip(), True
        s.merge(HmForecast(unit=code, year=year, hm_start=float(row[3]), hm_per_month=float(row[4])))
        for i, cell in enumerate(row[5:17], start=1):
            if cell and str(cell).upper().startswith("PS"):
                s.add(PsPlan(unit=code, month=date(year, i, 1), stage=int(str(cell)[2:])))
                out.saved += 1
    s.execute(delete(PsPart))
    for model in ("D39PX", "WA200", "WA150"):
        for part, _, qty, stage in wb[model].iter_rows(min_row=1, max_col=4, values_only=True):
            if part and isinstance(qty, int | float) and stage:
                s.add(PsPart(model=model, stage=str(stage).replace(" ", ""), part_no=str(part), qty=qty))
    return out


def budget_2024(s: Session, path: Path) -> Result:
    """Sheet 'MTD Maintenance Record Summary' dari file Budget Maintenance.

    Budget per unit di file hanya angka setahun, jadi dibagi rata 12 bulan. Budget total memakai
    baris 'Plan Buged' per bulan.
    """
    ws = _workbook(path)["MTD Maintenance Record Summary"]
    rows = list(ws.iter_rows(min_row=1, max_col=21, values_only=True))
    months = [d.date().replace(day=1) if isinstance(d, datetime) else None for d in rows[6][2:14]]
    out = Result()
    for m in months:
        s.execute(delete(Budget).where(Budget.month == m))
        s.execute(delete(Cost).where(Cost.month == m, Cost.category == "total"))
    for row in rows[7:]:
        label = str(row[1] or "")
        if label.startswith("Workshop") or str(row[0] or "").startswith("Workshop"):
            break
        if label.strip().lower().startswith("plan bug"):
            for m, v in zip(months, row[2:14], strict=True):
                s.add(Budget(unit=ALL_UNITS, month=m, amount=float(v or 0)))
            break
        code = units.normalize(label)
        if code is None:
            continue
        _ensure_unit(s, code)
        for m, v in zip(months, row[2:14], strict=True):
            amount = float(v) if isinstance(v, int | float) else 0.0
            s.add(Cost(unit=code, month=m, amount=amount))
            s.add(Budget(unit=code, month=m, amount=float(row[15] or 0) / 12, note="budget setahun dibagi 12"))
            out.saved += 1
    return out


def purchase_plan(s: Session, path: Path, year: int) -> Result:
    out = Result()
    s.execute(delete(PurchaseItem).where(PurchaseItem.year == year))
    for row in _workbook(path)["User Form"].iter_rows(min_row=10, max_col=14, values_only=True):
        line, name, qty, price = row[2], row[8], row[9], row[12]
        if not isinstance(line, int | float) or not name or not isinstance(qty, int | float):
            continue
        s.add(
            PurchaseItem(
                year=year, line=int(line), item_id=str(row[7] or ""), name=str(name).strip(),
                qty=float(qty), uom=str(row[10] or ""), price_usd=float(price or 0),
            )
        )
        out.saved += 1
    return out


def _read(path: Path) -> pd.DataFrame:
    if path.suffix.lower() in (".xlsx", ".xlsm"):
        return pd.read_excel(path, dtype=object)
    return pd.read_csv(path, dtype=object, sep=None, engine="python")


def _standardize(df: pd.DataFrame, kind: str) -> pd.DataFrame:
    spec = config.load("import_columns")[kind]
    lookup = {str(c).strip().lower(): c for c in df.columns}
    found = {}
    for name, aliases in spec["aliases"].items():
        col = next((lookup[a] for a in aliases if a in lookup), None)
        if col is not None:
            found[col] = name
    missing = [r for r in spec["required"] if r not in found.values()]
    if missing:
        raise ValueError(f"Kolom wajib tidak ditemukan: {', '.join(missing)}. Kolom di file: {', '.join(map(str, df.columns))}")
    return df[list(found)].rename(columns=found)


def _date(v: object) -> datetime | None:
    if v is None or pd.isna(v) or str(v).strip() == "":
        return None
    if isinstance(v, datetime):
        return pd.Timestamp(v).to_pydatetime()
    text = str(v).strip()
    # Tanggal ISO dibaca apa adanya. Selain itu dianggap format Indonesia, hari lebih dulu.
    iso = len(text) >= 10 and text[4] == "-"
    return pd.to_datetime(text, dayfirst=not iso).to_pydatetime()


def _text(v: object) -> str | None:
    return None if v is None or pd.isna(v) or str(v).strip() == "" else str(v).strip()


def table(s: Session, kind: str, path: Path) -> Result:
    """Import CSV atau Excel sesuai configs/import_columns.yaml. Baris salah ditolak dengan alasannya."""
    df = _standardize(_read(path), kind)
    if kind == "hour_meter":
        # Urut tanggal supaya setiap HM dibandingkan dengan HM sebelumnya, apa pun urutan di file.
        df = df.assign(_d=[_try_date(v) for v in df["day"]]).sort_values("_d", kind="stable").drop(columns="_d")
    save = {
        "hour_meter": _hour_meter, "breakdown": _breakdown, "maintenance_order": _order,
        "cost": _cost, "oil_sample": _oil,
    }[kind]
    out = Result()
    for i, row in df.iterrows():
        r = row.to_dict()
        try:
            code = units.normalize(r["unit"])
            if code is None or s.get(Unit, code) is None:
                raise ValueError(f"kode unit '{r['unit']}' tidak ada di daftar unit")
            save(s, code, r)
            s.flush()
            out.saved += 1
        except (ValueError, KeyError, TypeError) as e:
            out.rejected.append(f"baris {int(i) + 2}: {e}")
    return out


def _try_date(v: object):
    try:
        return pd.Timestamp(_date(v))
    except (ValueError, TypeError):
        return pd.NaT


def check_hour_meter(s: Session, unit: str, day: date, hm: float) -> str | None:
    """Alasan HM tidak wajar, atau None kalau wajar. Pembandingnya HM valid terdekat sebelum dan sesudah."""
    if day > db.today():
        return "tanggal di masa depan"
    q = select(HourMeter).where(HourMeter.unit == unit, HourMeter.valid.is_(True))
    before = s.scalars(q.where(HourMeter.day < day).order_by(HourMeter.day.desc())).first()
    after = s.scalars(q.where(HourMeter.day > day).order_by(HourMeter.day)).first()
    if before:
        if hm < before.hm:
            return f"HM turun dari {before.hm:g} ({before.day}) menjadi {hm:g}"
        limit = config.load("maintenance")["hour_meter"]["max_hours_per_day"] * (day - before.day).days
        if hm - before.hm > limit:
            return f"HM naik {hm - before.hm:g} jam dalam {(day - before.day).days} hari"
    if after and hm > after.hm:
        return f"HM {hm:g} lebih besar dari {after.hm:g} pada {after.day}"
    return None


def add_hour_meter(s: Session, unit: str, day: date, hm: float, source: str = "manual") -> HourMeter:
    if not (math.isfinite(hm) and hm >= 0):
        raise ValueError("HM harus angka nol atau lebih")
    reason = check_hour_meter(s, unit, day, hm)
    row = s.scalars(select(HourMeter).where(HourMeter.unit == unit, HourMeter.day == day, HourMeter.source == source)).first()
    if row is None:
        row = HourMeter(unit=unit, day=day, source=source)
        s.add(row)
    row.hm, row.valid, row.note = hm, reason is None, reason
    s.flush()
    return row


def _hour_meter(s: Session, code: str, r: dict) -> None:
    day = _date(r["day"])
    if day is None:
        raise ValueError("tanggal kosong")
    row = add_hour_meter(s, code, day.date(), float(r["hm"]), _text(r.get("source")) or "import")
    if not row.valid:
        raise ValueError(f"{code}: {row.note}. Disimpan sebagai tidak valid.")


def _breakdown(s: Session, code: str, r: dict) -> None:
    start, end = _date(r["started"]), _date(r.get("ended"))
    if start is None:
        raise ValueError("waktu mulai kosong")
    if end and end < start:
        raise ValueError("waktu selesai lebih awal dari waktu mulai")
    comp = _text(r.get("component")) or ""
    row = s.scalars(
        select(Breakdown).where(Breakdown.unit == code, Breakdown.started == start, Breakdown.component == comp)
    ).first() or Breakdown(unit=code, started=start, component=comp)
    row.ended, row.cause = end, _text(r.get("cause"))
    s.add(row)


def _order(s: Session, code: str, r: dict) -> None:
    mapping = config.load("import_columns")["maintenance_order"]["kind_map"]
    kind = mapping.get(str(r["kind"]).strip().upper())
    if kind is None:
        raise ValueError(f"tipe MO '{r['kind']}' belum ada di kind_map")
    created = _date(r["created"])
    if created is None or not _text(r["mo_no"]):
        raise ValueError("nomor MO atau tanggal dibuat kosong")
    planned, finished = _date(r.get("planned")), _date(r.get("finished"))
    s.merge(
        MaintenanceOrder(
            mo_no=_text(r["mo_no"]), unit=code, kind=kind, component=_text(r.get("component")),
            failure_code=_text(r.get("failure_code")), created=created.date(),
            planned=planned.date() if planned else None, finished=finished.date() if finished else None,
        )
    )


def _cost(s: Session, code: str, r: dict) -> None:
    month = _date(r["month"])
    if month is None:
        raise ValueError("bulan kosong")
    m, cat, mo = month.date().replace(day=1), _text(r.get("category")) or "total", _text(r.get("mo_no")) or ""
    row = s.scalars(select(Cost).where(Cost.unit == code, Cost.month == m, Cost.category == cat, Cost.mo_no == mo)).first()
    row = row or Cost(unit=code, month=m, category=cat, mo_no=mo)
    amount = float(r["amount"])
    if not math.isfinite(amount):
        raise ValueError("biaya kosong atau bukan angka")
    row.amount = amount
    row.corrosion = (_text(r.get("corrosion")) or "").lower() in ("1", "ya", "y", "true")
    s.add(row)


def _oil(s: Session, code: str, r: dict) -> None:
    status = str(r["lab_status"]).strip().upper()
    if status not in ("NORMAL", "CAUTION", "CRITICAL"):
        raise ValueError(f"status lab '{status}' tidak dikenal")
    sampled, received, reported = _date(r["sampled"]), _date(r.get("received")), _date(r.get("reported"))
    if sampled is None:
        raise ValueError("tanggal ambil sampel kosong")
    if received and received < sampled:
        raise ValueError("tanggal terima lab lebih awal dari tanggal ambil")
    hm = r.get("hm")
    s.merge(
        OilSample(
            lab_no=_text(r["lab_no"]), unit=code, component=str(r["component"]).strip().upper(),
            sampled=sampled.date(), received=received.date() if received else None,
            reported=reported.date() if reported else None,
            hm=float(hm) if _text(hm) else None, lab_status=status,
            results={k: float(r[k]) for k in OIL_FIELDS if _text(r.get(k))},
        )
    )


def costs_by_month(s: Session, year: int) -> tuple[dict, dict]:
    """(biaya, budget) per unit per bulan. Kunci '*' adalah total semua unit."""
    lo, hi = date(year, 1, 1), date(year, 12, 31)
    actual: dict = defaultdict(lambda: defaultdict(float))
    plan: dict = defaultdict(lambda: defaultdict(float))
    for c in s.scalars(select(Cost).where(Cost.month.between(lo, hi))):
        actual[c.unit][c.month.month] += c.amount
        actual[ALL_UNITS][c.month.month] += c.amount
    for b in s.scalars(select(Budget).where(Budget.month.between(lo, hi))):
        plan[b.unit][b.month.month] += b.amount
    return actual, plan
