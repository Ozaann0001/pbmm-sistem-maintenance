"""Laporan harian berformat tetap: UNIT | HM | PEKERJAAN | STATUS, satu baris satu pekerjaan.

Teks asli selalu disimpan terpisah dari hasil bacanya. Laporan yang sama tidak tersimpan dua kali.
"""

import hashlib
import re
from datetime import date

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from ..core import config, units
from ..core.db import Unit
from . import importers
from .tables import DailyReport, DailyReportLine

FORMAT = "UNIT | HM | PEKERJAAN | STATUS"


def hour_meter(text: str) -> float | None:
    """'4.240,5' dan '4240.5' sama artinya. '-' berarti HM tidak dibaca."""
    if text in ("", "-"):
        return None
    if re.fullmatch(r"\d{1,3}(\.\d{3})+(,\d+)?", text):
        text = text.replace(".", "")
    if not re.fullmatch(r"\d+([.,]\d+)?", text):
        raise ValueError(f"HM '{text}' bukan angka. Tulis - kalau HM tidak dibaca")
    return float(text.replace(",", "."))


def read_line(s: Session, line: str) -> tuple[str, float | None, str, str]:
    parts = [" ".join(p.split()) for p in line.split("|")]
    if len(parts) != 4:
        raise ValueError(f"Harus ada 4 bagian: {FORMAT}")
    unit, hm, work, status = units.normalize(parts[0]), hour_meter(parts[1]), parts[2], parts[3].upper()
    if unit is None or s.get(Unit, unit) is None:
        raise ValueError(f"Unit '{parts[0]}' tidak ada di daftar unit")
    if not work or len(work) > 200:
        raise ValueError("Pekerjaan wajib diisi, paling panjang 200 huruf")
    allowed = config.load("maintenance")["daily_report"]["statuses"]
    if status not in allowed:
        raise ValueError(f"Status '{parts[3]}' tidak dikenal. Pakai {', '.join(allowed)}")
    return unit, hm, work, status


def save(s: Session, day: date, text: str, by: str, message_id: str | None = None) -> dict:
    lines = [x.strip() for x in text.splitlines() if x.strip()]
    if not lines:
        raise ValueError("Laporan kosong")
    key = f"id:{message_id}" if message_id else "isi:" + hashlib.sha256("\n".join([str(day), *lines]).encode()).hexdigest()
    report = DailyReport(key=key, day=day, by=by, raw="\n".join(lines), rejected=0)
    try:
        with s.begin_nested():
            s.add(report)
    except IntegrityError:  # kunci unik di database, jadi dua kiriman bersamaan pun hanya tersimpan satu
        report = s.scalars(select(DailyReport).where(DailyReport.key == key).with_for_update()).one()
        if not report.rejected:
            return {"duplicate": True, "saved": 0, "lines": []}
    out = []
    for text_line in lines:
        problem = None
        try:
            unit, hm, work, status = read_line(s, text_line)
            if hm is not None:
                problem = importers.add_hour_meter(s, unit, day, hm, "laporan").note
            q = select(DailyReportLine).where(DailyReportLine.unit == unit, DailyReportLine.day == day, DailyReportLine.work == work)
            row = s.scalars(q).first() or DailyReportLine(unit=unit, day=day, work=work)
            row.hm, row.status, row.by = hm, status, by
            s.add(row)
            s.flush()
            saved = True
        except ValueError as e:
            problem, saved = str(e), False
        out.append({"text": text_line, "saved": saved, "problem": problem})
    report.rejected = sum(not x["saved"] for x in out)
    return {"duplicate": False, "saved": len(out) - report.rejected, "lines": out}
