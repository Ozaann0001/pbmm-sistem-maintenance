"""Alert bersama untuk tiga modul. Satu masalah hanya punya satu alert yang terbuka."""

import logging
import os
from dataclasses import dataclass

import httpx
from sqlalchemy import select
from sqlalchemy.orm import Session

from .db import Alert

log = logging.getLogger(__name__)


@dataclass(frozen=True)
class Finding:
    module: str
    rule: str
    subject: str
    message: str
    pic: str
    source: str
    ref: str = ""

    @property
    def key(self) -> str:
        return f"{self.module}:{self.rule}:{self.subject}:{self.ref}"


def sync(s: Session, findings: list[Finding], module: str, rules: set[str] | None = None) -> dict[str, int]:
    """Buat alert baru, perbarui yang masih ada, dan tutup yang masalahnya sudah hilang.

    Alert yang ditutup manual tidak dibuka lagi selama masalahnya masih sama. Kalau masalah sempat
    hilang lalu muncul kembali, alert baru dibuat.
    """
    rows = s.scalars(select(Alert).where(Alert.module == module).order_by(Alert.id)).all()
    latest = {a.key: a for a in rows}
    seen: set[str] = set()
    count = {"new": 0, "resolved": 0}
    for f in findings:
        if f.key in seen:
            continue
        seen.add(f.key)
        old = latest.get(f.key)
        if old and not old.resolved:
            old.message = f.message
            continue
        s.add(
            Alert(
                key=f.key, module=f.module, rule=f.rule, subject=f.subject,
                message=f.message, pic=f.pic, source=f.source,
            )
        )
        count["new"] += 1
    for key, a in latest.items():
        gone = key not in seen and (rules is None or a.rule in rules)
        if gone and not a.resolved:
            if a.status != "closed":
                count["resolved"] += 1
            a.status, a.resolved = "closed", True
    s.flush()
    return count


def deliver(s: Session) -> int:
    """Kirim alert yang belum terkirim ke webhook. Yang gagal dicoba lagi pada putaran berikutnya."""
    url = os.getenv("ALERT_WEBHOOK_URL")
    if not url:
        return 0
    sent = 0
    # Baris dikunci di PostgreSQL, supaya dua proses tidak mengirim alert yang sama.
    q = select(Alert).where(Alert.sent.is_(False), Alert.status == "open").order_by(Alert.id).with_for_update(skip_locked=True)
    for a in s.scalars(q):
        try:
            httpx.post(
                url,
                json={"text": f"[{a.pic}] {a.subject}: {a.message}", "id": a.id, "module": a.module, "source": a.source},
                timeout=10,
            ).raise_for_status()
        except httpx.HTTPError as e:
            log.warning("alert %s belum terkirim: %s", a.id, type(e).__name__)
            break
        a.sent = True
        sent += 1
    return sent
