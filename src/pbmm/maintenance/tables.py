"""Tabel maintenance."""

from datetime import date, datetime

from sqlalchemy import JSON, ForeignKey, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from ..core.db import Base, now


class HourMeter(Base):
    """Pembacaan hour meter. Angka yang tidak wajar tetap disimpan dengan valid = false dan alasannya di note."""

    __tablename__ = "hour_meters"
    __table_args__ = (UniqueConstraint("unit", "day", "source"),)
    id: Mapped[int] = mapped_column(primary_key=True)
    unit: Mapped[str] = mapped_column(ForeignKey("units.code"), index=True)
    day: Mapped[date]
    hm: Mapped[float]
    source: Mapped[str] = mapped_column(String(32), default="manual")
    valid: Mapped[bool] = mapped_column(default=True)
    note: Mapped[str | None]


class HmForecast(Base):
    """HM awal tahun dan pemakaian per bulan dari Draft PS."""

    __tablename__ = "hm_forecasts"
    unit: Mapped[str] = mapped_column(ForeignKey("units.code"), primary_key=True)
    year: Mapped[int] = mapped_column(primary_key=True)
    hm_start: Mapped[float]
    hm_per_month: Mapped[float]


class PsPlan(Base):
    """Rencana PS dari Draft PS, satu baris per unit per bulan."""

    __tablename__ = "ps_plans"
    __table_args__ = (UniqueConstraint("unit", "month"),)
    id: Mapped[int] = mapped_column(primary_key=True)
    unit: Mapped[str] = mapped_column(ForeignKey("units.code"), index=True)
    month: Mapped[date]
    stage: Mapped[int]
    parts_ready: Mapped[bool] = mapped_column(default=False)
    due: Mapped[date | None]
    done: Mapped[date | None]
    mo_no: Mapped[str | None] = mapped_column(String(32))


class PsPart(Base):
    """Daftar part untuk tiap tahap PS menurut model unit."""

    __tablename__ = "ps_parts"
    id: Mapped[int] = mapped_column(primary_key=True)
    model: Mapped[str] = mapped_column(String(32), index=True)
    stage: Mapped[str] = mapped_column(String(32))
    part_no: Mapped[str] = mapped_column(String(64))
    qty: Mapped[float]


class Budget(Base):
    """unit = '*' berarti total semua unit."""

    __tablename__ = "budgets"
    unit: Mapped[str] = mapped_column(String(16), primary_key=True)
    month: Mapped[date] = mapped_column(primary_key=True)
    amount: Mapped[float]
    note: Mapped[str | None]


class Cost(Base):
    """Biaya aktual per unit dan bulan."""

    __tablename__ = "costs"
    __table_args__ = (UniqueConstraint("unit", "month", "category", "mo_no"),)
    id: Mapped[int] = mapped_column(primary_key=True)
    unit: Mapped[str] = mapped_column(String(16), index=True)
    month: Mapped[date]
    amount: Mapped[float]
    category: Mapped[str] = mapped_column(String(32), default="total")
    mo_no: Mapped[str] = mapped_column(String(32), default="")
    corrosion: Mapped[bool] = mapped_column(default=False)


class PurchaseItem(Base):
    """Item Annual Purchase Plan."""

    __tablename__ = "purchase_items"
    year: Mapped[int] = mapped_column(primary_key=True)
    line: Mapped[int] = mapped_column(primary_key=True)
    item_id: Mapped[str] = mapped_column(String(64))
    name: Mapped[str]
    qty: Mapped[float]
    uom: Mapped[str] = mapped_column(String(16))
    price_usd: Mapped[float]


class OilSample(Base):
    """Hasil lab oil analysis."""

    __tablename__ = "oil_samples"
    lab_no: Mapped[str] = mapped_column(String(32), primary_key=True)
    unit: Mapped[str] = mapped_column(ForeignKey("units.code"), index=True)
    component: Mapped[str] = mapped_column(String(32))
    sampled: Mapped[date]
    received: Mapped[date | None]
    reported: Mapped[date | None]
    hm: Mapped[float | None]
    lab_status: Mapped[str] = mapped_column(String(16))
    results: Mapped[dict] = mapped_column(JSON, default=dict)


class MaintenanceOrder(Base):
    """Salinan read-only dari SAP. MO tetap dibuat dan ditutup di SAP."""

    __tablename__ = "maintenance_orders"
    mo_no: Mapped[str] = mapped_column(String(32), primary_key=True)
    unit: Mapped[str] = mapped_column(ForeignKey("units.code"), index=True)
    kind: Mapped[str] = mapped_column(String(8))  # PM atau CM
    component: Mapped[str | None] = mapped_column(String(64))
    failure_code: Mapped[str | None] = mapped_column(String(32))
    created: Mapped[date]
    planned: Mapped[date | None]
    finished: Mapped[date | None]


class Breakdown(Base):
    """Riwayat breakdown untuk MTBF, MTTR, dan prioritas."""

    __tablename__ = "breakdowns"
    __table_args__ = (UniqueConstraint("unit", "started", "component"),)
    id: Mapped[int] = mapped_column(primary_key=True)
    unit: Mapped[str] = mapped_column(ForeignKey("units.code"), index=True)
    component: Mapped[str] = mapped_column(String(64), default="")
    started: Mapped[datetime]
    ended: Mapped[datetime | None]
    cause: Mapped[str | None]


class DailyReport(Base):
    """Teks laporan seperti yang dikirim. key mencegah laporan yang sama tersimpan dua kali."""

    __tablename__ = "daily_reports"
    id: Mapped[int] = mapped_column(primary_key=True)
    key: Mapped[str] = mapped_column(String(80), unique=True)
    day: Mapped[date] = mapped_column(index=True)
    by: Mapped[str] = mapped_column(String(64))
    received: Mapped[datetime] = mapped_column(default=now)
    raw: Mapped[str]
    rejected: Mapped[int] = mapped_column(default=0)  # baris yang ditolak. Selama masih ada, laporan boleh dikirim ulang


class DailyReportLine(Base):
    """Hasil baca laporan. Koreksi di hari yang sama memperbarui baris, bukan menambah."""

    __tablename__ = "daily_report_lines"
    __table_args__ = (UniqueConstraint("unit", "day", "work"),)
    id: Mapped[int] = mapped_column(primary_key=True)
    unit: Mapped[str] = mapped_column(ForeignKey("units.code"), index=True)
    day: Mapped[date]
    hm: Mapped[float | None]
    work: Mapped[str] = mapped_column(String(200))
    status: Mapped[str] = mapped_column(String(16))
    by: Mapped[str] = mapped_column(String(64))
