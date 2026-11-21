"""Tests de la API (SCRUM-57, SCRUM-79)."""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from backend.app.config import Settings
from backend.app.main import create_app


def client_for(database_url: str | None) -> TestClient:
    settings = Settings(
        _env_file=None,
        app_env="test",
        database_url=database_url,
        cors_origins="http://front.test",
        embeddings_enabled=False,
    )
    return TestClient(create_app(settings))


# --- sin base de datos -------------------------------------------------------------------------
def test_health_without_db():
    with client_for(None) as c:
        r = c.get("/health")
    assert r.status_code == 200
    assert r.json() == {
        "status": "ok",
        "env": "test",
        "db": "not_configured",
        "llm": "not_configured",
        "embeddings": "disabled",
    }


def test_cors_only_allows_frontend():
    with client_for(None) as c:
        ok = c.options("/health", headers={"Origin": "http://front.test", "Access-Control-Request-Method": "GET"})
        bad = c.options("/health", headers={"Origin": "http://evil.test", "Access-Control-Request-Method": "GET"})
    assert ok.headers.get("access-control-allow-origin") == "http://front.test"
    assert "access-control-allow-origin" not in bad.headers


@pytest.mark.parametrize(
    "params",
    [
        {},  # falta q
        {"q": "a"},  # demasiado corta
        {"q": "x" * 201},
        {"q": "robótica", "university": "UGR"},  # universidad fuera del MVP
        {"q": "robótica", "group_type": "lab"},  # tipo desconocido
        {"q": "robótica", "limit": 0},
        {"q": "robótica", "limit": 51},
        {"q": "robótica", "offset": -1},
    ],
)
def test_search_validation_errors(params):
    with client_for(None) as c:
        r = c.get("/search", params=params)
    assert r.status_code == 422


def test_search_without_db_is_controlled_503():
    with client_for(None) as c:
        r = c.get("/search", params={"q": "robótica"})
    assert r.status_code == 503
    assert r.json() == {"detail": "Base de datos no disponible"}


# --- integración con PostgreSQL + pgvector (seed sintético) ---------------------------------------
@pytest.mark.db
def test_health_with_db(seeded_db):
    with client_for(seeded_db) as c:
        assert c.get("/health").json()["db"] == "ok"


@pytest.mark.db
def test_search_returns_groups_with_evidence(seeded_db):
    with client_for(seeded_db) as c:
        r = c.get("/search", params={"q": "Visión por computador"})
    assert r.status_code == 200
    body = r.json()
    assert body["total"] >= 1
    top = body["results"][0]
    assert top["group_name"] == "Instituto de Sistemas Inteligentes Aplicados"
    assert "line.name" in top["matched_fields"]
    assert top["matched_lines"][0]["name"] == "Visión por computador industrial"
    assert top["official_url"].startswith("https://")


@pytest.mark.db
def test_search_accent_and_case_insensitive(seeded_db):
    with client_for(seeded_db) as c:
        a = c.get("/search", params={"q": "VISION COMPUTADOR"}).json()
        b = c.get("/search", params={"q": "visión computador"}).json()
    assert [x["group_id"] for x in a["results"]] == [x["group_id"] for x in b["results"]]


@pytest.mark.db
def test_search_filters_by_university_and_city(seeded_db):
    with client_for(seeded_db) as c:
        all_ = c.get("/search", params={"q": "aprendizaje automático explicable"}).json()
        upv = c.get("/search", params={"q": "aprendizaje automático explicable", "university": "UPV"}).json()
        madrid = c.get("/search", params={"q": "aprendizaje automático explicable", "city": "madrid"}).json()
        both = c.get(
            "/search", params={"q": "aprendizaje automático explicable", "university": "UPV", "city": "Madrid"}
        ).json()
    assert {r["university_code"] for r in all_["results"]} == {"UPV", "UC3M"}
    assert {r["university_code"] for r in upv["results"]} == {"UPV"}
    assert {r["city"] for r in madrid["results"]} == {"Madrid"}
    assert both["total"] == 0


@pytest.mark.db
def test_search_only_stopwords_returns_empty(seeded_db):
    with client_for(seeded_db) as c:
        r = c.get("/search", params={"q": "de la y el"})
    assert r.status_code == 200 and r.json()["total"] == 0


@pytest.mark.db
def test_search_pagination(seeded_db):
    with client_for(seeded_db) as c:
        p1 = c.get("/search", params={"q": "datos sistemas aguas", "limit": 1}).json()
        p2 = c.get("/search", params={"q": "datos sistemas aguas", "limit": 1, "offset": 1}).json()
    assert p1["total"] == p2["total"] >= 2
    assert p1["results"][0]["group_id"] != p2["results"][0]["group_id"]


@pytest.mark.db
def test_search_filters_by_group_type(seeded_db):
    q = {"q": "aprendizaje automático explicable"}
    with client_for(seeded_db) as c:
        all_ = c.get("/search", params=q).json()
        inst = c.get("/search", params={**q, "group_type": "institute"}).json()
        grp = c.get("/search", params={**q, "group_type": "group"}).json()
        both = c.get("/search", params={**q, "group_type": ["institute", "group"]}).json()
    assert {r["group_type"] for r in inst["results"]} == {"institute"}
    assert {r["group_type"] for r in grp["results"]} == {"group"}
    assert both["total"] == all_["total"] == inst["total"] + grp["total"]


# --- SCRUM-112: /ready y X-Request-ID -----------------------------------------------------------
def test_ready_with_db_down_is_503():
    settings = Settings(
        _env_file=None,
        app_env="test",
        database_url="postgresql://nobody:x@127.0.0.1:1/none?connect_timeout=1",
        gemini_api_key="fake-key",
        embeddings_enabled=False,
    )
    with TestClient(create_app(settings, llm=object())) as c:
        r = c.get("/ready")
    assert r.status_code == 503
    body = r.json()
    assert body["status"] == "not_ready"
    assert body["checks"]["db"].startswith("error")
    assert body["checks"]["llm"] == "configured"
    assert "fake-key" not in r.text


def test_ready_without_db_or_llm_is_503():
    with client_for(None) as c:
        r = c.get("/ready")
    assert r.status_code == 503
    assert r.json()["checks"] == {"db": "not_configured", "llm": "not_configured"}


def test_request_id_is_propagated_or_generated():
    with client_for(None) as c:
        echoed = c.get("/health", headers={"X-Request-ID": "abc-123"})
        generated = c.get("/health")
        invalid = c.get("/health", headers={"X-Request-ID": "bad id with spaces"})
    assert echoed.headers["X-Request-ID"] == "abc-123"
    assert len(generated.headers["X-Request-ID"]) == 32
    assert invalid.headers["X-Request-ID"] != "bad id with spaces"
