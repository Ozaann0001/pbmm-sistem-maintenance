"""Jalankan semua aturan alert. Dipanggil terjadwal setiap jam dan setelah data baru masuk."""

from datetime import date

from sqlalchemy import text
from sqlalchemy.orm import Session

from . import alerts, db, modules


def run_rules(s: Session, today: date | None = None) -> dict:
    today = today or db.today()
    if s.get_bind().dialect.name == "postgresql":  # jadwal per jam dan tombol hitung ulang bisa berjalan bersamaan
        s.execute(text("SELECT pg_advisory_xact_lock(7201)"))
    out = {
        m: alerts.sync(s, modules.load(m, name).findings(s, today), m)
        for m, name in modules.RULES.items() if m in modules.INSTALLED
    }
    s.commit()  # simpan dulu, supaya webhook yang gagal tidak membatalkan alert
    out["terkirim"] = alerts.deliver(s)
    return out
