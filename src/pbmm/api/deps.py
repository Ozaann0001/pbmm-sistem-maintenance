"""Bagian API yang dipakai semua modul."""

from fastapi import HTTPException
from fastapi.responses import FileResponse
from sqlalchemy.orm import Session

from ..core import config, db, units
from ..core.db import Unit


def get_session():
    with db.session() as s:
        yield s


def unit_code(s: Session, text: str) -> str:
    code = units.normalize(text)
    if code is None or s.get(Unit, code) is None:
        raise HTTPException(404, f"Unit '{text}' tidak ada di daftar unit")
    return code


def row_dict(o, *fields: str) -> dict:
    return {f: getattr(o, f) for f in fields}


def image_file(path: str | None) -> FileResponse:
    """Gambar hanya dibuka lewat id, bukan lewat nama file dari browser."""
    root = config.storage_dir().resolve()
    full = (root / path).resolve() if path else None
    if full is None or not full.is_relative_to(root) or not full.is_file():
        raise HTTPException(404, "Gambar tidak ada")
    return FileResponse(full, headers={"Cache-Control": "private, no-store"})
