"""/opportunities con datos reales y afinidad oportunidad <-> grupo (SCRUM-108)."""

from __future__ import annotations

from datetime import date, timedelta

import psycopg
import pytest

from backend.app.embeddings import EmbeddingService, to_pgvector
from pipeline.opportunities.affinity import link_groups, opportunity_text, run
from tests.conftest import FakeEmbedder
from tests.test_api import client_for

TODAY = date.today()
OPPS = [
    # (type, title, organization, description, level, location, deadline, status)
    ("phd", "Contrato predoctoral en hidrología y cambio climático", "Agencia Estatal de Investigación",
     "Tesis sobre gestión del agua y clima.", "doctorado", "Valencia", TODAY + timedelta(days=30), "open"),
    ("postdoc", "Postdoc en aprendizaje automático", "Universitat Politècnica de València",
     "Machine learning e inteligencia artificial.", "postdoc", "València", TODAY + timedelta(days=10), "open"),
    ("scholarship", "Beca de bioinformática genómica", "Universitat de València",
     "Análisis genómico.", "grado", "Burjassot", None, "upcoming"),
    ("grant", "Ayuda caducada de materiales", "AEI", "Materiales compuestos.", "investigador", "España",
     TODAY - timedelta(days=5), "open"),
    ("grant", "Convocatoria cerrada de clima", "AEI", "Hidrología.", "investigador", "Madrid",
     TODAY + timedelta(days=60), "closed"),
]  # fmt: skip


@pytest.fixture(scope="module")
def opp_db(embedded_db):
    with psycopg.connect(embedded_db) as conn:
        conn.execute("DELETE FROM opportunity")
        # Grupos propios (otros tests desactivan los del seed): uno de agua (UPV) y uno de genómica (UV).
        for code, ext, name in (("UPV", "OPP-TEST-WATER", "Hidrología y agua"), ("UV", "OPP-TEST-GEN", "Genómica")):
            vec = to_pgvector(FakeEmbedder().encode([name])[0])
            conn.execute(
                "INSERT INTO research_group (university_id, external_id, name, official_url, source_url, embedding) "
                "SELECT id, %s, %s, 'https://t.test', 'https://t.test', %s::extensions.vector "
                "FROM university WHERE code = %s "
                "ON CONFLICT (university_id, external_id) DO UPDATE SET active = true, embedding = EXCLUDED.embedding",
                (ext, name, vec, code),
            )
        for i, (t, title, org, desc, level, loc, deadline, status) in enumerate(OPPS):
            conn.execute(
                "INSERT INTO opportunity (type, title, organization, description, level, location, deadline, "
                "status, url, source, source_url) VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,'test','https://t.test')",
                (t, title, org, desc, level, loc, deadline, status, f"https://t.test/{i}"),
            )
        conn.commit()
        report = run(conn, embedder=FakeEmbedder(), min_score=0.5)
        # Idempotente: una segunda pasada no recalcula embeddings ni duplica enlaces.
        again = run(conn, embedder=FakeEmbedder(), min_score=0.5)
    assert report["embebidas"] == len(OPPS) and again["embebidas"] == 0
    assert report["enlaces"] == again["enlaces"] > 0
    yield embedded_db
    with psycopg.connect(embedded_db) as conn:  # no contaminar otros tests
        conn.execute("DELETE FROM opportunity")
        conn.execute("DELETE FROM research_group WHERE external_id LIKE 'OPP-TEST-%'")


@pytest.fixture
def oc(opp_db):
    with client_for(opp_db) as client:
        client.app.state.embeddings = EmbeddingService(embedder=FakeEmbedder())
        yield client


def _gid(db, external_id):
    with psycopg.connect(db) as conn:
        return conn.execute("SELECT id FROM research_group WHERE external_id = %s", (external_id,)).fetchone()[0]


def _titles(r):
    assert r.status_code == 200, r.text
    return [o["title"] for o in r.json()["items"]]


def test_opportunity_text():
    assert opportunity_text("T", None, " d ", "grado") == "T. grado. d"


@pytest.mark.db
def test_defaults_exclude_closed_and_expired_sorted_by_deadline(oc):
    r = oc.get("/opportunities")
    titles = _titles(r)
    assert titles == [OPPS[1][1], OPPS[0][1], OPPS[2][1]]  # deadline asc, sin plazo al final
    assert r.json()["total"] == 3
    assert len(_titles(oc.get("/opportunities", params={"include_expired": True}))) == 4
    closed = _titles(oc.get("/opportunities", params={"status": "closed"}))
    assert closed == [OPPS[4][1]]


@pytest.mark.db
def test_filters_and_pagination(oc):
    assert _titles(oc.get("/opportunities", params={"type": ["phd", "scholarship"]})) == [OPPS[0][1], OPPS[2][1]]
    assert _titles(oc.get("/opportunities", params={"level": "Doctorado"})) == [OPPS[0][1]]
    assert _titles(oc.get("/opportunities", params={"location": "valencia"})) == [OPPS[1][1], OPPS[0][1]]
    assert _titles(oc.get("/opportunities", params={"q": "GENOMICA"})) == [OPPS[2][1]]
    assert OPPS[2][1] in _titles(oc.get("/opportunities", params={"university": "uv"}))
    assert OPPS[0][1] in _titles(oc.get("/opportunities", params={"university": "UPV"}))
    page = oc.get("/opportunities", params={"limit": 1, "offset": 1}).json()
    assert page["total"] == 3 and [o["title"] for o in page["items"]] == [OPPS[0][1]]
    empty = oc.get("/opportunities", params={"offset": 50}).json()
    assert empty["total"] == 3 and empty["items"] == []
    assert oc.get("/opportunities", params={"type": "nope"}).status_code == 422


@pytest.mark.db
def test_group_affinity(oc, opp_db):
    water = _gid(opp_db, "OPP-TEST-WATER")
    r = oc.get("/opportunities", params={"group_id": water}).json()
    assert r["items"] and r["items"][0]["title"] == OPPS[0][1]
    assert all(water in o["group_ids"] and 0.5 <= o["score"] <= 1 for o in r["items"])
    assert oc.get(f"/groups/{water}/opportunities").json()["items"] == r["items"]
    assert oc.get("/opportunities", params={"group_id": 999999}).json()["total"] == 0


@pytest.mark.db
def test_profile_affinity(oc):
    r = oc.get("/opportunities", params={"profile": "me interesa el machine learning", "min_score": 0.5}).json()
    assert [o["title"] for o in r["items"]] == [OPPS[1][1]]
    assert r["items"][0]["score"] > 0.9


@pytest.mark.db
def test_link_groups_threshold(opp_db):
    with psycopg.connect(opp_db) as conn:
        assert link_groups(conn, top=5, min_score=1.01) == 0
        assert link_groups(conn, top=1, min_score=0.5) <= len(OPPS)
        link_groups(conn, top=5, min_score=0.5)
