"""Isi Atlas CMMS dengan unit, lokasi, hour meter, dan usulan work order PBMM.

Atlas tetap aplikasi terpisah (AGPL-3.0). Modul ini hanya memanggil API-nya.
"""

import os
import time
import uuid

import httpx
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..core.db import Alert, Unit

# Batas versi gratis di kode Atlas commit 8221b6f, api/.../utils/Consts.java.
FREE_LIMITS = {"assets": 50, "locations": 10, "meters": 10, "work-orders": 30}


class Atlas:
    def __init__(self, url: str, email: str, password: str):
        self.http = httpx.Client(base_url=url.rstrip("/"), timeout=60)
        r = self.http.post("/auth/signin", json={"email": email, "password": password, "type": "CLIENT"})
        r.raise_for_status()
        self.http.headers["Authorization"] = f"Bearer {r.json()['accessToken']}"

    def names(self, entity: str, field: str = "name") -> set[str]:
        out, page = set(), 0
        while True:
            r = self.http.post(f"/{entity}/search", json={"filterFields": [], "pageNum": page, "pageSize": 100, "sortField": "id", "direction": "ASC"})
            r.raise_for_status()
            body = r.json()
            out |= {x[field] for x in body["content"]}
            page += 1
            if page >= body["totalPages"]:
                return out

    def add(self, entity: str, rows: list[dict], field: str = "name") -> int:
        """Kirim baris yang belum ada, lalu tunggu sampai import selesai diproses."""
        have = self.names(entity, field)
        new = [r for r in rows if r[field] not in have]
        if not new:
            return 0
        r = self.http.post(f"/import/{entity}", params={"uuid": str(uuid.uuid4())}, json=new)
        r.raise_for_status()
        if not r.json().get("success", True):
            raise RuntimeError(f"Atlas menolak import {entity}: {r.json().get('message')}")
        want = {x[field] for x in new}
        for _ in range(60):
            if want <= self.names(entity, field):
                return len(new)
            time.sleep(1)
        raise TimeoutError(f"Import {entity} belum selesai setelah 60 detik. Cek log atlas-cmms-backend.")


def connect() -> Atlas:
    missing = [k for k in ("ATLAS_URL", "ATLAS_EMAIL", "ATLAS_PASSWORD") if not os.getenv(k)]
    if missing:
        raise RuntimeError(f"Isi dulu di .env: {', '.join(missing)}")
    return Atlas(os.environ["ATLAS_URL"], os.environ["ATLAS_EMAIL"], os.environ["ATLAS_PASSWORD"])


def seed(s: Session, atlas: Atlas, pilot: list[str], licensed: bool = False) -> dict[str, int]:
    """Semua unit aktif masuk sebagai asset. Hour meter hanya untuk unit pilot selama versi gratis."""
    units = s.scalars(select(Unit).where(Unit.active).order_by(Unit.code)).all()
    unknown = set(pilot) - {u.code for u in units}
    if unknown:
        raise ValueError(f"Unit pilot tidak dikenal: {', '.join(sorted(unknown))}")
    rows = {
        "locations": [{"name": loc, "address": "PBMM"} for loc in sorted({u.location for u in units if u.location})],
        "assets": [
            {"name": u.code, "locationName": u.location, "category": u.kind, "model": u.model or "", "manufacturer": "Komatsu", "status": "OPERATIONAL"}
            for u in units
        ],
        "meters": [{"name": f"HM {u.code}", "unit": "jam", "updateFrequency": 7, "assetName": u.code, "locationName": u.location}
                   for u in units if u.code in pilot],
    }
    q = select(Alert).where(Alert.rule.in_(["oil_abnormal", "score_3", "score_4"]), Alert.status != "closed").order_by(Alert.id)
    codes = {u.code for u in units}
    orders = [
        {"title": f"[Usulan {a.id}] {a.subject}", "description": f"{a.message} Sumber: {a.source}. MO resmi tetap dibuat di SAP.",
         "priority": "HIGH", "status": "OPEN", "assetName": a.subject}
        for a in s.scalars(q) if a.subject in codes
    ]
    if not licensed:
        for name, items in (*rows.items(), ("work-orders", orders)):
            if len(items) > FREE_LIMITS[name]:
                raise ValueError(f"{len(items)} {name} melebihi batas versi gratis Atlas ({FREE_LIMITS[name]})")
    out = {name: atlas.add(name, items) for name, items in rows.items()}
    out["work-orders"] = atlas.add("work-orders", orders, field="title")
    return out
