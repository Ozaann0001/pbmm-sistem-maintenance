"""Tulis docs/SCHEMA.md dari definisi tabel di kode: python scripts/schema.py"""

from pathlib import Path

from sqlalchemy import UniqueConstraint

from pbmm.core import modules
from pbmm.core.db import Base

HEAD = """# Schema

Dibuat dari kode dengan `python scripts/schema.py`. Jangan diubah manual, karena test menolak file yang berbeda dari kode.
Kolom waktu disimpan dalam UTC. Kolom tanggal mengikuti tanggal di lokasi kerja.
"""


def text() -> str:
    for m in modules.INSTALLED:
        modules.load(m, "tables")
    out = [HEAD]
    for c in sorted((m.class_ for m in Base.registry.mappers), key=lambda c: c.__tablename__):
        t = c.__table__
        out.append(f"## {t.name}\n\n{c.__doc__}\n\n| Kolom | Tipe | Wajib | Kunci |\n|---|---|---|---|")
        for col in t.columns:
            keys = ["primary key"] * col.primary_key + [f"ke `{f.target_fullname}`" for f in col.foreign_keys] + ["unik"] * bool(col.unique)
            out.append(f"| `{col.name}` | {col.type} | {'tidak' if col.nullable else 'ya'} | {', '.join(keys)} |")
        for u in t.constraints:
            if isinstance(u, UniqueConstraint) and len(u.columns) > 1:
                out.append(f"\nTidak boleh dobel: {', '.join(f'`{x.name}`' for x in u.columns)}.")
        out.append("")
    return "\n".join(out).rstrip() + "\n"


if __name__ == "__main__":
    Path("docs/SCHEMA.md").write_text(text(), encoding="utf-8")
