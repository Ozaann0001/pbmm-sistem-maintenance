"""API dan dashboard. Route tiap improvement ada di folder modulnya."""

import os
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import Depends, FastAPI, HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..core import db, modules
from ..core.db import Alert, Unit
from ..core.runner import run_rules
from .auth import User, current_user, need
from .deps import get_session, row_dict

STATIC = Path(__file__).parent / "static"


@asynccontextmanager
async def lifespan(_: FastAPI):
    db.init()
    yield


# Daftar API hanya dibuka di laptop developer.
DOCS = {} if os.getenv("PBMM_DEV") == "1" else {"docs_url": None, "redoc_url": None, "openapi_url": None}
app = FastAPI(title="PBMM Sistem Maintenance", lifespan=lifespan, **DOCS)
HEADERS = {
    "Content-Security-Policy": "default-src 'self'; img-src 'self' blob: data:; style-src 'self' 'unsafe-inline'; "
    "object-src 'none'; base-uri 'none'; form-action 'self'; frame-ancestors 'none'",
    "X-Content-Type-Options": "nosniff",
    "X-Frame-Options": "DENY",
    "Referrer-Policy": "no-referrer",
}


@app.middleware("http")
async def security_headers(request: Request, call_next):
    response = await call_next(request)
    if request.url.path != "/docs":  # halaman /docs hanya ada di laptop developer dan memuat script dari luar
        response.headers.update(HEADERS)
    if request.url.path.startswith("/api/"):
        response.headers.setdefault("Cache-Control", "no-store")
    return response


@app.exception_handler(RequestValidationError)
def invalid_input(_: Request, e: RequestValidationError) -> JSONResponse:
    """Nilai yang ditolak tidak dikirim balik, karena NaN dan Infinity tidak bisa ditulis sebagai JSON."""
    return JSONResponse({"detail": [{k: x[k] for k in ("type", "loc", "msg")} for x in e.errors()]}, 422)


@app.get("/api/health")
def health() -> dict:
    return {"status": "ok"}


@app.get("/api/me")
def me(user: User = Depends(current_user)) -> dict:
    return {"name": user.name, "role": user.role, "modules": modules.INSTALLED}


@app.get("/api/units")
def list_units(s: Session = Depends(get_session), _: User = Depends(current_user)) -> list[dict]:
    rows = s.scalars(select(Unit).where(Unit.active.is_(True)).order_by(Unit.code))
    return [row_dict(u, "code", "kind", "location") for u in rows]


# Alert


@app.get("/api/alerts")
def list_alerts(status: str = "active", s: Session = Depends(get_session), _: User = Depends(current_user)) -> list[dict]:
    q = select(Alert).order_by(Alert.created.desc(), Alert.id.desc()).limit(500)
    q = q.where(Alert.status != "closed") if status == "active" else q.where(Alert.status == status)
    fields = ("id", "module", "rule", "subject", "message", "pic", "source", "status", "created", "handled_by", "note")
    return [row_dict(a, *fields) for a in s.scalars(q)]


class Handle(BaseModel):
    status: str = Field(pattern="^(ack|closed)$")
    note: str = Field(default="", max_length=500)


@app.post("/api/alerts/{alert_id}")
def handle_alert(
    alert_id: int, body: Handle, s: Session = Depends(get_session),
    user: User = Depends(need("mekanik", "foreman", "planner", "spv", "qhse")),
) -> dict:
    a = s.get(Alert, alert_id)
    if a is None:
        raise HTTPException(404, "Alert tidak ada")
    if body.status == "closed" and not body.note.strip():
        raise HTTPException(422, "Tulis tindakan yang sudah dilakukan sebelum menutup alert")
    a.status, a.note, a.handled_by = body.status, body.note.strip() or a.note, user.name
    return {"ok": True}


@app.post("/api/rules/run")
def run(s: Session = Depends(get_session), _: User = Depends(need("planner", "spv", "sistem"))) -> dict:
    return run_rules(s)


for name in modules.INSTALLED:
    app.include_router(modules.load(name, "routes").router)

app.mount("/", StaticFiles(directory=STATIC, html=True), name="web")
