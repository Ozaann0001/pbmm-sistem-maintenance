"""Satu format kode unit untuk semua sumber data."""

import csv
import re
from pathlib import Path

from sqlalchemy.orm import Session

from .db import Unit

_PATTERN = re.compile(r"\b(DZ|WL)[\s\-_]*0*(\d{1,3})\b", re.IGNORECASE)


def normalize(text: object) -> str | None:
    """'Dozer DZ 08', 'DZ008', dan 'dz-8' menjadi 'DZ-08'. Kode lain menjadi None."""
    m = _PATTERN.search(str(text or ""))
    return f"{m[1].upper()}-{int(m[2]):02d}" if m else None


def kind(code: str) -> str:
    return "Bulldozer" if code.startswith("DZ") else "Wheel loader"


def import_csv(s: Session, path: Path) -> int:
    """Daftar unit dari CSV berkolom unit dan location. Unit yang sudah ada diperbarui."""
    with open(path, encoding="utf-8-sig", newline="") as f:
        rows = list(csv.DictReader(f))
    for i, r in enumerate(rows, 2):
        code = normalize(r.get("unit"))
        if code is None:
            raise ValueError(f"baris {i}: kode unit '{r.get('unit')}' tidak dikenal")
        s.merge(Unit(code=code, kind=kind(code), location=(r.get("location") or "").strip() or None, active=True))
    return len(rows)
