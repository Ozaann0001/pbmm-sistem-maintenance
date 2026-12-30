"""API maintenance: hour meter, jadwal PS, budget, dan KPI."""

from datetime import date, timedelta
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..api.auth import User, current_user, need
from ..api.deps import get_session, row_dict, unit_code
from ..core import config, db
from ..core.db import Alert, Unit
from . import cost_range, daily_report, importers, kpi, ps, rbi, rules
from .tables import Breakdown, Cost, DailyReport, DailyReportLine, HmForecast, HourMeter, MaintenanceOrder, OilSample, PsPlan

router = APIRouter()
Year = Annotated[int, Query(ge=2000, le=2100)]


class HmIn(BaseModel):
    unit: str
    day: date
    hm: float = Field(ge=0, allow_inf_nan=False)


@router.post("/api/hour-meters")
def add_hm(body: HmIn, s: Session = Depends(get_session), _: User = Depends(need("mekanik", "foreman", "planner", "sistem"))) -> dict:
    if body.day > db.today():
        raise HTTPException(422, "Tanggal di masa depan")
    row = importers.add_hour_meter(s, unit_code(s, body.unit), body.day, body.hm)
    return {"valid": row.valid, "note": row.note}


class ReportIn(BaseModel):
    day: date
    text: str = Field(max_length=10_000)
    message_id: str | None = Field(default=None, min_length=1, max_length=64)
    check_only: bool = False


@router.post("/api/daily-reports")
def add_report(body: ReportIn, s: Session = Depends(get_session), user: User = Depends(need("mekanik", "foreman", "planner", "sistem"))) -> dict:
    if body.day > db.today():
        raise HTTPException(422, "Tanggal di masa depan")
    try:
        out = daily_report.save(s, body.day, body.text, user.name, body.message_id)
    except ValueError as e:
        raise HTTPException(422, str(e)) from None
    if body.check_only:
        s.rollback()
    return out


@router.get("/api/daily-reports")
def list_reports(s: Session = Depends(get_session), _: User = Depends(current_user)) -> list[dict]:
    rows = s.scalars(select(DailyReport).order_by(DailyReport.id.desc()).limit(30))
    return [row_dict(r, "id", "day", "by", "received", "raw") for r in rows]


@router.get("/api/unit-status")
def unit_status(s: Session = Depends(get_session), _: User = Depends(current_user)) -> list[dict]:
    last = rules.latest_hm(s)
    out = []
    for u in s.scalars(select(Unit).where(Unit.active.is_(True)).order_by(Unit.code)):
        h = last.get(u.code)
        n = ps.next_service(h.hm) if h else None
        out.append({
            "code": u.code, "kind": u.kind, "location": u.location, "hm": h.hm if h else None, "hm_day": h.day if h else None,
            "next_ps": n.stage if n else None, "next_ps_hm": n.at_hm if n else None,
        })
    return out


@router.get("/api/ps-plan")
def ps_plan(year: Year, s: Session = Depends(get_session), _: User = Depends(current_user)) -> list[dict]:
    q = select(PsPlan).where(PsPlan.month.between(date(year, 1, 1), date(year, 12, 31))).order_by(PsPlan.unit, PsPlan.month)
    return [row_dict(p, "id", "unit", "month", "stage", "parts_ready", "due", "done", "mo_no") for p in s.scalars(q)]


@router.get("/api/years")
def years(s: Session = Depends(get_session), _: User = Depends(current_user)) -> dict:
    """Tahun yang punya data, supaya dashboard langsung membuka tahun yang terisi."""
    return {
        "ps": sorted(set(s.scalars(select(HmForecast.year)))),
        "cost": sorted({m.year for m in s.scalars(select(Cost.month).distinct())}),
    }


@router.get("/api/ps-board")
def ps_board(year: Year, s: Session = Depends(get_session), _: User = Depends(current_user)) -> list[dict]:
    """Rencana PS per unit, lengkap dengan batas HM dan PS yang belum ada di rencana."""
    out = []
    q = select(HmForecast, Unit).join(Unit, Unit.code == HmForecast.unit).where(HmForecast.year == year).order_by(HmForecast.unit)
    for fc, u in s.execute(q):
        months = PsPlan.month.between(date(year, 1, 1), date(year, 12, 31))
        plan = list(s.scalars(select(PsPlan).where(PsPlan.unit == fc.unit, months).order_by(PsPlan.month)))
        pairs, missing = ps.match_plan(plan, fc.hm_start, fc.hm_per_month, year)
        at = {p.id: e.at_hm for p, e in pairs}
        out.append({
            "unit": fc.unit, "location": u.location, "hm_start": fc.hm_start, "hm_per_month": fc.hm_per_month,
            "plan": [row_dict(p, "id", "month", "stage", "parts_ready", "due", "done", "mo_no") | {"at_hm": at.get(p.id)} for p in plan],
            "missing": [{"stage": e.stage, "at_hm": e.at_hm, "month": e.month} for e in missing],
        })
    return out


@router.get("/api/unit-detail/{code}")
def unit_detail(code: str, s: Session = Depends(get_session), _: User = Depends(current_user)) -> dict:
    code = unit_code(s, code)
    limits = config.load("maintenance")["oil"]["limits"]
    last = s.scalars(select(Cost.month).where(Cost.unit == code).order_by(Cost.month.desc())).first()
    costs = None
    if last:
        actual, plan = importers.costs_by_month(s, last.year)
        costs = {"year": last.year, "months": [{"month": m, "actual": actual[code].get(m), "budget": plan[code].get(m)} for m in range(1, 13)]}
    hm = s.scalars(select(HourMeter).where(HourMeter.unit == code).order_by(HourMeter.day.desc()).limit(60))
    oil = s.scalars(select(OilSample).where(OilSample.unit == code).order_by(OilSample.sampled))
    orders = s.scalars(select(MaintenanceOrder).where(MaintenanceOrder.unit == code).order_by(MaintenanceOrder.created.desc()).limit(50))
    downs = s.scalars(select(Breakdown).where(Breakdown.unit == code).order_by(Breakdown.started.desc()).limit(50))
    reports = s.scalars(select(DailyReportLine).where(DailyReportLine.unit == code).order_by(DailyReportLine.day.desc(), DailyReportLine.id.desc()).limit(30))
    alerts = s.scalars(select(Alert).where(Alert.subject == code, Alert.status != "closed").order_by(Alert.id))
    return {
        **row_dict(s.get(Unit, code), "code", "kind", "model", "location"),
        "costs": costs,
        "hour_meters": [row_dict(h, "day", "hm", "valid", "note") for h in hm],
        "oil": [row_dict(o, "lab_no", "component", "sampled", "received", "hm", "lab_status", "results") | {"limits": limits.get(o.component, {})} for o in oil],
        "orders": [row_dict(m, "mo_no", "kind", "component", "failure_code", "created", "planned", "finished") for m in orders],
        "breakdowns": [row_dict(b, "component", "started", "ended", "cause") for b in downs],
        "reports": [row_dict(r, "day", "hm", "work", "status", "by") for r in reports],
        "alerts": [row_dict(a, "id", "message", "pic", "source", "status") for a in alerts],
    }


class PlanIn(BaseModel):
    parts_ready: bool | None = None
    due: date | None = None
    done: date | None = None
    mo_no: str | None = Field(default=None, max_length=32)


@router.patch("/api/ps-plan/{plan_id}")
def update_plan(plan_id: int, body: PlanIn, s: Session = Depends(get_session), _: User = Depends(need("planner"))) -> dict:
    p = s.get(PsPlan, plan_id)
    if p is None:
        raise HTTPException(404, "Jadwal PS tidak ada")
    for k, v in body.model_dump(exclude_unset=True).items():
        setattr(p, k, v)
    return {"ok": True}


@router.get("/api/budget")
def budget(year: Year, s: Session = Depends(get_session), _: User = Depends(current_user)) -> dict:
    actual, plan = importers.costs_by_month(s, year)
    key = importers.ALL_UNITS
    last = max(actual[key], default=0)
    months, a, b = [], 0.0, 0.0
    for m in range(1, 13):
        a, b = a + actual[key].get(m, 0), b + plan[key].get(m, 0)
        months.append({"month": m, "actual": a if m <= last else None, "budget": b if plan[key] else None})
    by_unit = []
    for u in sorted(set(actual) | set(plan)):
        if u == key:
            continue
        au = sum(v for m, v in actual[u].items() if m <= last)
        bu = sum(v for m, v in plan[u].items() if m <= last)
        by_unit.append({"unit": u, "actual": au, "budget": bu, "over": au / bu - 1 if bu else None})
    return {"cumulative": months, "units": sorted(by_unit, key=lambda r: -(r["over"] or -9))}


@router.get("/api/cost-range")
def get_cost_range(year: Year, s: Session = Depends(get_session), _: User = Depends(current_user)) -> dict:
    return cost_range.forecast(s, year)


@router.get("/api/priority")
def priority(s: Session = Depends(get_session), _: User = Depends(current_user)) -> dict:
    return rbi.ranking(s)


@router.get("/api/kpi")
def kpis(
    first: date | None = None, last: date | None = None, s: Session = Depends(get_session), _: User = Depends(current_user)
) -> list[dict]:
    last = last or db.today()
    first = first or last - timedelta(days=30)
    if first > last:
        raise HTTPException(422, "Tanggal awal setelah tanggal akhir")
    return kpi.by_unit(s, first, last)
