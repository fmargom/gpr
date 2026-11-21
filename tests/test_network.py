"""/network: grafo micelio de grupos que comparten proyectos o publicaciones (SCRUM-121)."""

from __future__ import annotations

import psycopg
import pytest

from tests.test_api import client_for


def test_network_needs_db():
    with client_for(None) as c:
        assert c.get("/network").status_code == 503


@pytest.mark.parametrize("params", [{"limit": 0}, {"limit": 5000}, {"university": "X"}])
def test_network_validates_params(params):
    with client_for(None) as c:
        assert c.get("/network", params=params).status_code == 422


@pytest.fixture
def dbc(seeded_db):
    with client_for(seeded_db) as client:
        yield client


def _gid(conn, external_id: str) -> int:
    return conn.execute("SELECT id FROM research_group WHERE external_id = %s", (external_id,)).fetchone()[0]


@pytest.mark.db
def test_network_aggregates_shared_projects_and_publications(dbc, seeded_db):
    with psycopg.connect(seeded_db, autocommit=True) as conn:
        a, b = sorted([_gid(conn, "SEED-UV-01"), _gid(conn, "SEED-UV-02")])
        proj = conn.execute(
            "INSERT INTO project (source, external_id, title, source_url) VALUES ('test', 'NET-1', 'Red micelio', 'x') "
            "RETURNING id"
        ).fetchone()[0]
        pub = conn.execute(
            "INSERT INTO publication (openalex_id, title, source_url) VALUES ('WNET1', 'P', 'x') RETURNING id"
        ).fetchone()[0]
        for g in (a, b):
            conn.execute("INSERT INTO group_project (group_id, project_id, source_url) VALUES (%s, %s, 'x')", (g, proj))
            conn.execute(
                "INSERT INTO group_publication (group_id, publication_id, source_url) VALUES (%s, %s, 'x')", (g, pub)
            )
        try:
            body = dbc.get("/network").json()
            edge = next(e for e in body["edges"] if (e["source"], e["target"]) == (a, b))
            assert edge["shared_projects"] >= 1 and edge["shared_publications"] >= 1
            assert edge["weight"] == edge["shared_projects"] + edge["shared_publications"]
            ids = {n["id"] for n in body["nodes"]}
            assert {a, b} <= ids
            assert all(n["university_code"] == "UV" for n in body["nodes"] if n["id"] in (a, b))

            scoped = dbc.get("/network", params={"university": "uv", "limit": 1}).json()
            assert len(scoped["edges"]) <= 1
            with_all = {n["id"] for n in scoped["nodes"]}
            total = conn.execute(
                """SELECT count(*) FROM research_group g JOIN university u ON u.id = g.university_id
                   WHERE u.code = 'UV' AND g.active AND g.duplicate_of IS NULL"""
            ).fetchone()[0]
            assert len(with_all) >= total
        finally:
            conn.execute("DELETE FROM project WHERE id = %s", (proj,))
            conn.execute("DELETE FROM publication WHERE id = %s", (pub,))
