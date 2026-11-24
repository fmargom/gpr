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


@pytest.mark.db
def test_network_aggregates_shared_projects_and_publications(dbc, seeded_db):
    # Datos propios: otros tests desactivan grupos del seed.
    with psycopg.connect(seeded_db, autocommit=True) as conn:
        uni = conn.execute(
            "INSERT INTO university (code, name, city, source_url) VALUES ('NETU', 'Univ. Micelio', 'Soria', 'x') "
            "RETURNING id"
        ).fetchone()[0]
        a, b, c = (
            conn.execute(
                "INSERT INTO research_group (university_id, external_id, name, official_url, source_url) "
                "VALUES (%s, %s, %s, 'x', 'x') RETURNING id",
                (uni, f"NET-{n}", f"Grupo {n}"),
            ).fetchone()[0]
            for n in (1, 2, 3)
        )
        proj = conn.execute(
            "INSERT INTO project (source, external_id, title, source_url) VALUES ('test', 'NET-1', 'Red', 'x') "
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
            body = dbc.get("/network", params={"university": "netu"}).json()
            assert body["edges"] == [
                {"source": a, "target": b, "shared_projects": 1, "shared_publications": 1, "weight": 2}
            ]
            # Con `university` vienen todos sus grupos, también los que no tienen aristas.
            assert {n["id"] for n in body["nodes"]} == {a, b, c}
            assert {n["university_code"] for n in body["nodes"]} == {"NETU"}

            conn.execute("UPDATE research_group SET active = false WHERE id = %s", (b,))
            assert dbc.get("/network", params={"university": "NETU"}).json()["edges"] == []
        finally:
            conn.execute("DELETE FROM project WHERE id = %s", (proj,))
            conn.execute("DELETE FROM publication WHERE id = %s", (pub,))
            conn.execute("DELETE FROM university WHERE id = %s", (uni,))
