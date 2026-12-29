from datetime import date
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from pbmm.api.app import app
from pbmm.core import config, db

ROOT = Path(__file__).resolve().parents[1]


@pytest.fixture(autouse=True)
def env(tmp_path, monkeypatch):
    monkeypatch.setenv("PBMM_STORAGE", str(tmp_path / "storage"))
    monkeypatch.setenv("PBMM_CONFIGS", str(ROOT / "configs"))
    monkeypatch.setenv("PBMM_CORROSION_MODEL", str(tmp_path / "tidak-ada.onnx"))
    for key in ("DATABASE_URL", "PBMM_API_KEYS", "PBMM_DEV", "ALERT_WEBHOOK_URL"):
        monkeypatch.delenv(key, raising=False)
    load = config.load  # disimpan karena ada test yang mengganti config.load
    load.cache_clear()
    db.reset_engine()
    db.init()
    yield
    db.reset_engine()
    load.cache_clear()


@pytest.fixture
def s():
    with db.session() as session:
        for code, loc in (("DZ-91", "Area A"), ("WL-89", "Area B"), ("WL-82", "Area C")):
            session.add(db.Unit(code=code, kind="x", location=loc))
        session.flush()
        yield session


@pytest.fixture
def today():
    return date(2026, 12, 27)


ROLES = ("mekanik", "foreman", "planner", "spv", "qhse")


def key(role):
    return {"X-API-Key": f"{role}-" + "k" * 24}


@pytest.fixture
def web(monkeypatch):
    monkeypatch.setenv("PBMM_API_KEYS", ",".join(f"Uji {r}:{r}:{r}-{'k' * 24}" for r in ROLES))
    with db.session() as s:
        s.add(db.Unit(code="WL-82", kind="Wheel loader", location="Area C"))
    with TestClient(app) as c:
        yield c
