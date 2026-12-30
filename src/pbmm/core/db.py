"""Koneksi database dan tabel bersama. Tabel tiap improvement ada di <modul>/tables.py. SQLite untuk development, PostgreSQL untuk server."""

import os
from contextlib import contextmanager
from datetime import UTC, date, datetime, timedelta, timezone

from sqlalchemy import String, create_engine, event
from sqlalchemy.orm import DeclarativeBase, Mapped, Session, mapped_column, sessionmaker

from . import config, modules


def now() -> datetime:
    """UTC tanpa tzinfo, sama di SQLite dan PostgreSQL."""
    return datetime.now(UTC).replace(tzinfo=None)


def today(at: datetime | None = None) -> date:
    """Tanggal di lokasi kerja. Tanpa ini, isian sebelum jam 08.00 WITA ditolak server yang memakai UTC."""
    hours = float(os.getenv("PBMM_UTC_OFFSET") or 8)
    return (at or datetime.now(UTC)).astimezone(timezone(timedelta(hours=hours))).date()


class Base(DeclarativeBase):
    pass


class Unit(Base):
    """Daftar unit. Kode unit menjadi acuan semua tabel lain."""

    __tablename__ = "units"
    code: Mapped[str] = mapped_column(String(16), primary_key=True)
    kind: Mapped[str] = mapped_column(String(32))
    model: Mapped[str | None] = mapped_column(String(32))
    location: Mapped[str | None] = mapped_column(String(32))
    active: Mapped[bool] = mapped_column(default=True)


class Alert(Base):
    """Pekerjaan atau tindakan aktif, satu PIC per baris. Waktu disimpan dalam UTC."""

    __tablename__ = "alerts"
    id: Mapped[int] = mapped_column(primary_key=True)
    key: Mapped[str] = mapped_column(String(200), index=True)
    module: Mapped[str] = mapped_column(String(16), index=True)
    rule: Mapped[str] = mapped_column(String(32))
    subject: Mapped[str] = mapped_column(String(64))
    message: Mapped[str]
    pic: Mapped[str] = mapped_column(String(16))
    source: Mapped[str]
    status: Mapped[str] = mapped_column(String(12), default="open")  # open, ack, closed
    created: Mapped[datetime] = mapped_column(default=now)
    updated: Mapped[datetime] = mapped_column(default=now, onupdate=now)
    handled_by: Mapped[str | None] = mapped_column(String(64))
    note: Mapped[str | None]
    sent: Mapped[bool] = mapped_column(default=False)
    resolved: Mapped[bool] = mapped_column(default=False)  # masalahnya sudah hilang dari data


_engine = None


def engine():
    global _engine
    if _engine is None:
        url = config.database_url()
        config.storage_dir()
        _engine = create_engine(url, pool_pre_ping=True)
        if url.startswith("sqlite"):

            @event.listens_for(_engine, "connect")
            def _fk(conn, _):
                conn.isolation_level = None  # transaksi diatur lewat BEGIN di bawah, supaya rollback dan savepoint bekerja
                conn.execute("PRAGMA foreign_keys=ON")
                conn.execute("PRAGMA journal_mode=WAL")

            @event.listens_for(_engine, "begin")
            def _begin(conn):
                conn.exec_driver_sql("BEGIN")

    return _engine


def init() -> None:
    for m in modules.INSTALLED:
        modules.load(m, "tables")
    Base.metadata.create_all(engine())


def reset_engine() -> None:
    """Dipakai test supaya tiap test punya database sendiri."""
    global _engine
    if _engine is not None:
        _engine.dispose()
    _engine = None


@contextmanager
def session() -> Session:
    s = sessionmaker(engine(), expire_on_commit=False)()
    try:
        yield s
        s.commit()
    except Exception:
        s.rollback()
        raise
    finally:
        s.close()
