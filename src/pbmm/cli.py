"""Perintah untuk operator dan jadwal otomatis. Lihat `pbmm --help`."""

import argparse
import json
import logging
import time
from datetime import date
from pathlib import Path

from .core import db, modules, units
from .core.runner import run_rules

log = logging.getLogger(__name__)


def show(x) -> None:
    print(json.dumps(x, indent=2, ensure_ascii=False, default=str), flush=True)


def _jobs(every: float) -> None:
    """Pekerjaan rutin: hitung ulang alert, lalu jalankan pembersihan milik modul."""
    while True:
        try:
            with db.session() as s:
                show(run_rules(s))
                if "qhse" in modules.INSTALLED:
                    show({"gambar_dihapus": modules.load("qhse", "pipeline").purge_expired(s)})
        except Exception:
            if not every:
                raise
            log.exception("pekerjaan rutin gagal, dicoba lagi pada putaran berikutnya")
        if not every:
            return
        time.sleep(every)


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(prog="pbmm", description=__doc__)
    sub = p.add_subparsers(dest="cmd", required=True)
    sub.add_parser("init", help="buat tabel database")
    c = sub.add_parser("import-units", help="daftar unit (CSV: unit, location)")
    c.add_argument("file", type=Path)
    c = sub.add_parser("run-rules", help="hitung semua alert")
    c.add_argument("--date", type=date.fromisoformat, help="hitung seolah hari ini tanggal tersebut")
    c = sub.add_parser("jobs", help="hitung alert dan hapus gambar lama")
    c.add_argument("--every", type=float, default=0, help="ulangi setiap sekian detik")
    handlers = {}
    for m in modules.INSTALLED:
        handlers |= modules.load(m, "commands").add(sub)
    a = p.parse_args(argv)

    db.init()
    if a.cmd in handlers:
        return handlers[a.cmd](a) or 0
    if a.cmd == "jobs":
        _jobs(a.every)
        return 0
    with db.session() as s:
        if a.cmd == "init":
            show({"database": "siap"})
        elif a.cmd == "import-units":
            show({"tersimpan": units.import_csv(s, a.file)})
        else:
            show(run_rules(s, a.date))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
