"""KPI maintenance. Nilai yang datanya belum ada dikembalikan None, bukan nol."""

from datetime import date, datetime, time, timedelta

from sqlalchemy import select
from sqlalchemy.orm import Session

from ..core.db import Unit
from .tables import Breakdown, HourMeter, MaintenanceOrder


def downtime_hours(rows: list[Breakdown], start: datetime, end: datetime) -> float:
    """Breakdown yang tumpang tindih di unit yang sama hanya dihitung sekali."""
    spans = sorted((max(b.started, start), min(b.ended or end, end)) for b in rows if b.started < end)
    total, cursor = 0.0, start
    for a, b in spans:
        a = max(a, cursor)
        if b > a:
            total += (b - a).total_seconds() / 3600
            cursor = b
    return total


def by_unit(s: Session, first: date, last: date) -> list[dict]:
    start = datetime.combine(first, time())
    end = datetime.combine(last + timedelta(days=1), time())
    calendar = (end - start).total_seconds() / 3600
    # Tanpa satu pun data breakdown, PA 100% akan menyesatkan. Karena itu dibiarkan kosong.
    any_breakdown = s.scalars(select(Breakdown.id)).first() is not None
    out = []
    for u in s.scalars(select(Unit).where(Unit.active.is_(True)).order_by(Unit.code)):
        bds = [
            b for b in s.scalars(select(Breakdown).where(Breakdown.unit == u.code, Breakdown.started < end))
            if (b.ended or end) > start
        ]
        hms = s.scalars(
            select(HourMeter).where(HourMeter.unit == u.code, HourMeter.valid.is_(True), HourMeter.day.between(first, last))
            .order_by(HourMeter.day)
        ).all()
        run = hms[-1].hm - hms[0].hm if len(hms) > 1 else None
        down = downtime_hours(bds, start, end) if any_breakdown else None
        fails = len([b for b in bds if b.started >= start])
        closed = [b for b in bds if b.ended and b.started >= start]
        pms = s.scalars(
            select(MaintenanceOrder).where(
                MaintenanceOrder.unit == u.code, MaintenanceOrder.kind == "PM", MaintenanceOrder.planned.between(first, last)
            )
        ).all()
        on_time = [m for m in pms if m.finished and m.finished <= m.planned + timedelta(days=7)]
        out.append({
            "unit": u.code,
            "location": u.location,
            "pa": None if down is None else 1 - down / calendar,
            "mtbf_hours": run / fails if run is not None and fails else None,
            "mttr_hours": sum((b.ended - b.started).total_seconds() for b in closed) / 3600 / len(closed) if closed else None,
            "pm_compliance": len(on_time) / len(pms) if pms else None,
            "run_hours": run,
        })
    return out
