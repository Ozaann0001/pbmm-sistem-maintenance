"""Jalankan semua aturan alert. Dipanggil terjadwal setiap jam dan setelah data baru masuk."""

from datetime import date

from sqlalchemy.orm import Session

from . import alerts, modules


def run_rules(s: Session, today: date | None = None) -> dict:
    today = today or date.today()
    out = {
        m: alerts.sync(s, modules.load(m, name).findings(s, today), m)
        for m, name in modules.RULES.items() if m in modules.INSTALLED
    }
    s.commit()  # simpan dulu, supaya webhook yang gagal tidak membatalkan alert
    out["terkirim"] = alerts.deliver(s)
    return out
