import re

from conftest import key

from pbmm.api.app import app


def test_auth(web, monkeypatch):
    assert web.get("/api/health").status_code == 200
    assert web.get("/api/alerts").status_code == 401
    assert web.get("/api/alerts", headers={"X-API-Key": "salah"}).status_code == 401
    assert web.get("/api/me", headers=key("planner")).json() ["role"] == "planner"
    monkeypatch.delenv("PBMM_API_KEYS")
    assert web.get("/api/alerts").status_code == 401  # tanpa API key terdaftar, API tetap tertutup


def test_every_data_route_needs_a_key(web):
    # Dibaca dari skema API supaya route milik modul ikut diperiksa.
    paths = {p: ops for p, ops in app.openapi()["paths"].items() if p != "/api/health"}
    assert any(f"/api/{x}" in p for p in paths for x in ("hour-meters", "corrosion", "qhse"))
    for path, ops in paths.items():
        for method in ops:
            url = re.sub(r"{\w+}", "1", path)
            assert web.request(method.upper(), url).status_code == 401, f"{method} {path}"


def test_header_keamanan_dan_docs_tertutup(web):
    r = web.get("/")
    assert "frame-ancestors 'none'" in r.headers["content-security-policy"] and r.headers["x-content-type-options"] == "nosniff"
    assert web.get("/api/health").headers["cache-control"] == "no-store"
    assert web.get("/docs").status_code == web.get("/openapi.json").status_code == 404
