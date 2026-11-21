"""Contratos de API: /universities y /compare con datos reales (SCRUM-111); /opportunities aún stub (SCRUM-99)."""

from __future__ import annotations

import psycopg
import pytest

from tests.test_api import client_for


@pytest.fixture
def c():
    with client_for(None) as client:
        yield client


def test_universities_and_compare_need_db(c):
    assert c.get("/universities").status_code == 503
    assert c.get("/universities/UPV/stats").status_code == 503
    assert c.get("/compare", params={"ids": "UPV,UV"}).status_code == 503


@pytest.fixture
def dbc(seeded_db):
    with client_for(seeded_db) as client:
        yield client


def _group_id(db: str, external_id: str) -> int:
    with psycopg.connect(db) as conn:
        return conn.execute("SELECT id FROM research_group WHERE external_id = %s", (external_id,)).fetchone()[0]


@pytest.mark.db
def test_universities(dbc, seeded_db):
    r = dbc.get("/universities")
    assert r.status_code == 200
    unis = {u["code"]: u for u in r.json()}
    assert {"UPV", "UV", "UC3M"} <= set(unis)
    assert all({"city", "latitude", "image_credit", "logo_url", "groups"} <= set(u) for u in r.json())
    with psycopg.connect(seeded_db) as conn:
        expected = conn.execute(
            """SELECT count(*) FROM research_group g JOIN university u ON u.id = g.university_id
               WHERE u.code = 'UPV' AND g.active AND g.duplicate_of IS NULL"""
        ).fetchone()[0]
    assert unis["UPV"]["groups"] == expected > 0


@pytest.mark.db
def test_university_stats(dbc, seeded_db):
    r = dbc.get("/universities/upv/stats")
    assert r.status_code == 200
    body = r.json()
    assert body["code"] == "UPV"
    kpis = body["kpis"]
    assert set(kpis) == {"groups", "lines", "researchers", "publications", "projects"}
    assert kpis["groups"] > 0 and kpis["lines"] >= 3 * 4 and kpis["researchers"] > 0
    types = {t["label"]: t["count"] for t in body["group_types"]}
    assert {"institute", "department", "centre"} <= set(types)
    assert sum(types.values()) == kpis["groups"]
    assert body["cities"] == [{"label": "Valencia", "count": kpis["groups"]}]
    assert body["top_areas"] and body["top_areas"][0]["count"] >= body["top_areas"][-1]["count"]
    assert dbc.get("/universities/XX/stats").status_code == 404


@pytest.mark.db
def test_university_stats_counts_sdg_publications_and_only_active_groups(dbc, seeded_db):
    gid = _group_id(seeded_db, "SEED-UV-01")
    with psycopg.connect(seeded_db, autocommit=True) as conn:
        line = conn.execute("SELECT id, sdg FROM research_line WHERE group_id = %s LIMIT 1", (gid,)).fetchone()
        before = dbc.get("/universities/UV/stats").json()
        conn.execute("UPDATE research_line SET sdg = '{3,10}' WHERE id = %s", (line[0],))
        pub = conn.execute(
            "INSERT INTO publication (openalex_id, title, source_url) VALUES ('WSTATS1', 'P', 'x') RETURNING id"
        ).fetchone()[0]
        conn.execute(
            "INSERT INTO group_publication (group_id, publication_id, source_url) VALUES (%s, %s, 'x')", (gid, pub)
        )
        try:
            after = dbc.get("/universities/UV/stats").json()
            assert after["kpis"]["publications"] == before["kpis"]["publications"] + 1
            sdg = {s["sdg"]: s["count"] for s in after["sdg"]}
            assert sdg.get(3, 0) >= 1 and sdg.get(10, 0) >= 1
            g = dbc.get("/compare", params={"ids": f"{gid},{_group_id(seeded_db, 'SEED-UV-02')}"}).json()
            assert g["items"][0]["kpis"]["publications"] == 1
            assert {s["sdg"] for s in g["items"][0]["sdg"]} >= {3, 10}

            conn.execute("UPDATE research_group SET active = false WHERE id = %s", (gid,))
            inactive = dbc.get("/universities/UV/stats").json()
            assert inactive["kpis"]["groups"] == before["kpis"]["groups"] - 1
            assert inactive["kpis"]["publications"] == before["kpis"]["publications"]
            assert dbc.get("/compare", params={"ids": f"{gid},{_group_id(seeded_db, 'SEED-UV-02')}"}).status_code == 404
        finally:
            conn.execute("UPDATE research_group SET active = true WHERE id = %s", (gid,))
            conn.execute("UPDATE research_line SET sdg = %s WHERE id = %s", (line[1], line[0]))
            conn.execute("DELETE FROM publication WHERE id = %s", (pub,))


@pytest.mark.db
def test_compare_universities_and_groups(dbc, seeded_db):
    r = dbc.get("/compare", params={"ids": "UPV,uv,UC3M"})
    assert r.status_code == 200
    body = r.json()
    assert body["kind"] == "university"
    assert [i["id"] for i in body["items"]] == ["UPV", "UV", "UC3M"]
    assert body["items"][0]["kpis"] == dbc.get("/universities/UPV/stats").json()["kpis"]
    assert body["items"][2]["city"] == "Madrid"

    ids = [_group_id(seeded_db, "SEED-UPV-01"), _group_id(seeded_db, "SEED-UC3M-03")]
    r = dbc.get("/compare", params={"ids": ",".join(map(str, ids))})
    assert r.status_code == 200
    body = r.json()
    assert body["kind"] == "group"
    assert [i["id"] for i in body["items"]] == [str(i) for i in ids]
    first = body["items"][0]
    assert first["university_code"] == "UPV" and first["city"] == "Valencia"
    assert set(first["kpis"]) == {"lines", "researchers", "publications", "projects"}
    assert first["kpis"]["lines"] == 3 and first["top_areas"]


@pytest.mark.db
@pytest.mark.parametrize(
    ("ids", "status"),
    [
        ("UPV", 422),
        ("UPV,UPV", 422),
        ("UPV,UV,UC3M,UPV,101", 422),
        ("UPV,101", 422),
        ("UPV,ZZ", 404),
        ("999998,999999", 404),
    ],
)
def test_compare_errors(dbc, ids, status):
    assert dbc.get("/compare", params={"ids": ids}).status_code == status


def test_opportunities(c):
    all_ = c.get("/opportunities").json()
    assert all_["total"] == len(all_["items"]) >= 3
    assert {o["status"] for o in all_["items"]} <= {"open", "upcoming", "closed"}
    by_group = c.get("/opportunities", params={"group_id": 101}).json()["items"]
    assert by_group and all(101 in o["group_ids"] for o in by_group)
    assert by_group[0]["score"] >= by_group[-1]["score"]
    found = c.get("/opportunities", params={"q": "HIDROLOGICA"}).json()["items"]
    assert [o["id"] for o in found] == [1]
    assert c.get("/opportunities", params={"group_id": 999}).json()["total"] == 0
