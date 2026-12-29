"""Hitungan Periodic Service dari hour meter."""

import math
from dataclasses import dataclass
from datetime import date

from ..core import config


@dataclass(frozen=True)
class Service:
    at_hm: int
    stage: int
    month: date | None = None


def _rules() -> dict:
    return config.load("maintenance")["ps"]


def stage_at(hm: int) -> int:
    return next(st for st in _rules()["stages"] if hm % st == 0)


def next_service(hm: float) -> Service:
    step = _rules()["interval_hours"]
    at = (math.floor(hm / step) + 1) * step
    return Service(at, stage_at(at))


def match_plan(plan: list, hm_start: float, hm_per_month: float, year: int) -> tuple[list[tuple], list[Service]]:
    """Pasangkan baris rencana dengan batas HM. Hasil: pasangan (rencana, batas) dan batas yang tidak ada di rencana."""
    left, pairs, missing = list(plan), [], []
    for e in expected_services(hm_start, hm_per_month, year):
        # Pembulatan bulan di Draft PS bisa bergeser, jadi selisih sampai 2 bulan dianggap cocok.
        hit = next((p for p in left if p.stage == e.stage and abs(p.month.month - e.month.month) <= 2), None)
        if hit:
            left.remove(hit)
            pairs.append((hit, e))
        else:
            missing.append(e)
    return pairs, missing


def expected_services(hm_start: float, hm_per_month: float, year: int) -> list[Service]:
    """Semua batas PS dari HM awal Januari sampai awal Desember, sama dengan rentang Draft PS."""
    step = _rules()["interval_hours"]
    end = hm_start + hm_per_month * 11
    out = []
    at = (math.floor(hm_start / step) + 1) * step
    while at <= end:
        month = min(12, math.ceil((at - hm_start) / hm_per_month) + 1)
        out.append(Service(at, stage_at(at), date(year, month, 1)))
        at += step
    return out
