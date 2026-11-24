"""/groups, /groups/{id}, /research-lines, filtros nuevos de /search y campos OPP-13/14 de oportunidades
(SCRUM-127). Datos propios en una universidad de prueba: otros tests desactivan los grupos del seed."""

from __future__ import annotations

from datetime import date, timedelta

import psycopg
import pytest

from backend.app.opportunities import eligibility_summary, uncertainty_of
from tests.test_api import client_for


# --- sin base de datos -------------------------------------------------------------------------
def test_groups_need_db():
    with client_for(None) as c:
        assert c.get("/groups").status_code == 503
        assert c.get("/groups/1").status_code == 503
        assert c.get("/research-lines").status_code == 503


@pytest.mark.parametrize(
    "path,params",
    [
        ("/groups", {"limit": 0}),
        ("/groups", {"sdg": 18}),
        ("/groups", {"order": "x"}),
        ("/groups", {"active": "maybe"}),
        ("/research-lines", {"limit": 500}),
        ("/search", {"q": "agua", "sdg": 0}),
    ],
)
def test_groups_validate_params(path, params):
    with client_for(None) as c:
        assert c.get(path, params=params).status_code == 422


def test_eligibility_summary_and_uncertainty():
    assert eligibility_summary("phd", None, None).startswith("Titulados de máster")
    assert eligibility_summary("other", "Máster", None).startswith("Estudiantes o titulados de máster")
    long = "Tener nacionalidad de un estado miembro " * 10 + ". Otra frase."
    s = eligibility_summary("postdoc", "postdoc", long)
    assert "Requisitos según la fuente: Tener" in s and "Otra frase" not in s and len(s) < 260
    today = date.today()
    assert uncertainty_of(0.8, today, "euraxess") == "baja"
    assert uncertainty_of(None, today, "bdns") == "media"
    assert uncertainty_of(0.3, None, "web") == "alta"


# --- con base de datos -------------------------------------------------------------------------
@pytest.fixture(scope="module")
def grp_db(seeded_db):
    with psycopg.connect(seeded_db, autocommit=True) as conn:
        uni = conn.execute(
            "INSERT INTO university (code, name, city, source_url) VALUES ('GRPU', 'Univ. Grupos', 'Ávila', 'x') "
            "RETURNING id"
        ).fetchone()[0]

        def group(ext, name, area, active=True, gtype="group"):
            return conn.execute(
                "INSERT INTO research_group (university_id, external_id, name, area, group_type, active, "
                "official_url, source_url) VALUES (%s, %s, %s, %s, %s, %s, 'https://g.test/' || %s, 'https://s.test') "
                "RETURNING id",
                (uni, ext, name, area, gtype, active, ext),
            ).fetchone()[0]

        a = group("GA", "Hidrologia aplicada zz", "Agua")
        b = group("GB", "Bioquimica zz", "Salud")
        c = group("GC", "Grupo dormido zz", "Agua", active=False)
        d = group("GD", "Duplicado zz", "Agua")
        conn.execute("UPDATE research_group SET duplicate_of = %s WHERE id = %s", (a, d))
        # SCRUM-136: unidad (con padre) para el grupo a
        school = conn.execute(
            "INSERT INTO organizational_unit (university_id, name, type) VALUES (%s, 'Escuela zz', 'school') "
            "RETURNING id",
            (uni,),
        ).fetchone()[0]
        dept = conn.execute(
            "INSERT INTO organizational_unit (university_id, name, type, parent_unit_id) "
            "VALUES (%s, 'Departamento zz', 'department', %s) RETURNING id",
            (uni, school),
        ).fetchone()[0]
        conn.execute("UPDATE research_group SET unit_id = %s WHERE id = %s", (dept, a))
        for g, name, sdg in (
            (a, "Gestion del agua zzlinea", [6, 13]),
            (a, "Riego eficiente zzlinea", [6]),
            (b, "Proteinas zzlinea", [3]),
            (c, "Acuiferos zzlinea", [6]),
        ):
            conn.execute(
                "INSERT INTO research_line (group_id, name, sdg, source_url) VALUES (%s, %s, %s, 'x')", (g, name, sdg)
            )
        r1 = conn.execute(
            "INSERT INTO researcher (university_id, full_name, normalized_name, orcid, source_url) "
            "VALUES (%s, 'Ana Ruiz', 'ruiz, ana', '0000-0001-0000-0127', 'x') RETURNING id",
            (uni,),
        ).fetchone()[0]
        r2 = conn.execute(
            "INSERT INTO researcher (university_id, full_name, normalized_name, source_url) "
            "VALUES (%s, 'Bea Sanz', 'sanz, bea', 'x') RETURNING id",
            (uni,),
        ).fetchone()[0]
        conn.execute(
            "INSERT INTO group_researcher (group_id, researcher_id, role, source_url) VALUES (%s,%s,'member','x'),"
            "(%s,%s,'director','x')",
            (a, r1, a, r2),
        )
        pubs = [
            conn.execute(
                "INSERT INTO publication (openalex_id, title, year, cited_by_count, topics, source_url) "
                "VALUES (%s, %s, %s, 5, 'Hidrologia; Riego', 'x') RETURNING id",
                (f"WGRP{y}", f"Paper {y}", y),
            ).fetchone()[0]
            for y in (2020, 2024)
        ]
        for p in pubs:
            conn.execute(
                "INSERT INTO group_publication (group_id, publication_id, source_url) VALUES (%s,%s,'x')", (a, p)
            )
        conn.execute(
            "INSERT INTO researcher_publication (researcher_id, publication_id, source_url) VALUES (%s,%s,'x')",
            (r1, pubs[0]),
        )
        conn.execute(
            "INSERT INTO capability (group_id, name, kind, source_url) "
            "VALUES (%s, 'Ensayos de riego zz', 'service', 'x')",
            (a,),
        )
        proj = conn.execute(
            "INSERT INTO project (source, external_id, title, start_date, source_url) "
            "VALUES ('cordis', 'GRP-1', 'Proyecto agua', '2023-01-01', 'x') RETURNING id"
        ).fetchone()[0]
        conn.execute("INSERT INTO group_project (group_id, project_id, source_url) VALUES (%s,%s,'x')", (a, proj))
        opp = conn.execute(
            "INSERT INTO opportunity (type, title, level, deadline, status, url, source, source_url) "
            "VALUES ('phd', 'Doctorado zz agua', 'doctorado', %s, 'open', 'https://o.test/1', 'euraxess', 'x') "
            "RETURNING id",
            (date.today() + timedelta(days=30),),
        ).fetchone()[0]
        conn.execute("INSERT INTO opportunity_group (opportunity_id, group_id, score) VALUES (%s,%s,0.7)", (opp, a))
        # Palabra clave que no aparece en el nombre ni en la descripción de la línea
        conn.execute(
            "UPDATE research_line SET keywords = '{zzqkeyword,regadio}' WHERE name = 'Riego eficiente zzlinea'"
        )
        conn.execute("UPDATE project SET funder = 'European Commission', programme = 'HORIZON' WHERE id = %s", (proj,))
        yield {"a": a, "b": b, "c": c, "d": d, "school": school, "dept": dept}
        conn.execute("DELETE FROM opportunity WHERE id = %s", (opp,))
        conn.execute("DELETE FROM project WHERE id = %s", (proj,))
        conn.execute("DELETE FROM publication WHERE id = ANY(%s)", (pubs,))
        conn.execute("DELETE FROM university WHERE id = %s", (uni,))


@pytest.fixture
def gc(seeded_db, grp_db):
    with client_for(seeded_db) as client:
        yield client


@pytest.mark.db
def test_list_groups_defaults_and_counts(gc, grp_db):
    body = gc.get("/groups", params={"university": "grpu"}).json()
    assert [g["id"] for g in body["items"]] == [grp_db["b"], grp_db["a"]]  # activos, sin duplicado, por nombre
    a = next(g for g in body["items"] if g["id"] == grp_db["a"])
    assert (a["n_lines"], a["n_researchers"], a["n_publications"], a["n_projects"]) == (2, 2, 2, 1)
    assert a["dominant_sdg"] == 6 and a["sdgs"] == [6, 13] and a["city"] == "Ávila"
    assert body["total"] == 2


@pytest.mark.db
def test_list_groups_filters_and_order(gc, grp_db):
    ids = lambda **p: [g["id"] for g in gc.get("/groups", params={"university": "GRPU", **p}).json()["items"]]  # noqa: E731
    assert ids(order="activity")[0] == grp_db["a"]
    assert ids(area="agua") == [grp_db["a"]]
    assert ids(sdg=3) == [grp_db["b"]]
    assert ids(city="avila") == ids()
    assert ids(active="false") == [grp_db["c"]]
    assert set(ids(active="all")) == {grp_db["a"], grp_db["b"], grp_db["c"]}
    assert ids(q="bioqu") == [grp_db["b"]]
    assert ids(group_type="institute") == []
    assert gc.get("/groups", params={"university": "GRPU", "limit": 1, "offset": 5}).json()["total"] == 2


@pytest.mark.db
def test_group_detail(gc, grp_db):
    assert gc.get("/groups/999999999").status_code == 404
    g = gc.get(f"/groups/{grp_db['a']}").json()
    assert g["university"]["code"] == "GRPU" and g["active"] is True and g["retrieved_at"]
    assert [ln["sdg"] for ln in g["lines"]] == [[6, 13], [6]]
    assert [r["role"] for r in g["researchers"]] == ["director", "member"]
    assert g["researchers"][1]["orcid"] == "0000-0001-0000-0127"
    assert [p["year"] for p in g["publications"]] == [2024, 2020]
    assert g["projects"][0]["source"] == "cordis" and "73 %" in g["projects_note"]
    assert g["sdg_breakdown"][0] == {"sdg": 6, "name": "Agua limpia y saneamiento", "lines": 2}
    assert {s["name"] for s in g["sources"]} >= {"Portal oficial", "openalex", "cordis"}
    assert gc.get(f"/groups/{grp_db['b']}").json()["projects_note"] is None


@pytest.mark.db
def test_research_lines(gc, grp_db):
    def names(**p):
        return [ln["name"] for ln in gc.get("/research-lines", params={"university": "GRPU", **p}).json()["items"]]

    assert names() == ["Gestion del agua zzlinea", "Proteinas zzlinea", "Riego eficiente zzlinea"]
    assert names(sdg=13) == ["Gestion del agua zzlinea"]
    assert names(q="riego") == ["Riego eficiente zzlinea"]
    assert names(active="all", area="Agua") == [
        "Acuiferos zzlinea",
        "Gestion del agua zzlinea",
        "Riego eficiente zzlinea",
    ]
    item = gc.get("/research-lines", params={"group_id": grp_db["b"]}).json()["items"][0]
    assert item["group"]["id"] == grp_db["b"] and item["group"]["university_code"] == "GRPU"


@pytest.mark.db
def test_search_new_filters_and_fields(gc, grp_db):
    # GRPU no está en el catálogo de universidades de /search: se filtra por ciudad.
    base = {"q": "zzlinea", "city": "Ávila"}
    res = gc.get("/search", params=base).json()["results"]
    assert {r["group_id"] for r in res} == {grp_db["a"], grp_db["b"], grp_db["c"]}
    a = next(r for r in res if r["group_id"] == grp_db["a"])
    assert a["area"] == "Agua" and a["dominant_sdg"] == 6 and a["n_lines"] == 2 and a["n_publications"] == 2
    ids = lambda **p: {r["group_id"] for r in gc.get("/search", params=base | p).json()["results"]}  # noqa: E731
    assert ids(active=True) == {grp_db["a"], grp_db["b"]}
    assert ids(area="agua", active=True) == {grp_db["a"]}
    assert ids(sdg=3) == {grp_db["b"]}
    body = gc.get("/search", params=base | {"active": True, "limit": 1}).json()
    assert body["total"] == 2 and len(body["results"]) == 1


@pytest.mark.db
def test_opportunities_have_eligibility_and_uncertainty(gc, grp_db):
    items = gc.get(f"/groups/{grp_db['a']}/opportunities").json()["items"]
    assert items[0]["eligibility_summary"].startswith("Titulados de máster")
    assert items[0]["uncertainty"] == "baja"  # afinidad 0,7, con plazo y fuente oficial


# --- SCRUM-136: keywords en la búsqueda, unidad organizativa y financiador ---------------------------------------
@pytest.mark.db
def test_keyword_only_query_finds_line(gc, grp_db):
    """`zzqkeyword` solo está en research_line.keywords: antes no casaba (search_tsv no la contiene)."""
    body = gc.get("/search", params={"q": "zzqkeyword", "city": "Ávila"}).json()
    assert [r["group_id"] for r in body["results"]] == [grp_db["a"]]
    r = body["results"][0]
    assert "line.keywords" in r["matched_fields"] and "line.name" not in r["matched_fields"]
    assert r["matched_lines"][0]["name"] == "Riego eficiente zzlinea"
    assert r["matched_lines"][0]["keywords"] == ["zzqkeyword"]
    lines = gc.get("/research-lines", params={"q": "zzqkeyword"}).json()["items"]
    assert [ln["name"] for ln in lines] == ["Riego eficiente zzlinea"]


@pytest.mark.db
def test_keywords_tsv_trigger_and_idempotent_schema(seeded_db, grp_db):
    from tests.conftest import ROOT

    with psycopg.connect(seeded_db, autocommit=True) as conn:
        # Reaplicar el esquema y las funciones no falla ni cambia nada (idempotente)
        for f in ("create_schema.sql", "search.sql"):
            conn.execute((ROOT / "db" / f).read_text(encoding="utf-8"))
        stale = conn.execute(
            "SELECT count(*) FROM research_line WHERE keywords_tsv IS DISTINCT FROM gpr_keywords_tsv(keywords)"
        ).fetchone()[0]
        assert stale == 0
        hits = conn.execute(
            "SELECT group_id FROM search_concepts('[[\"zzqkeyword\"]]'::jsonb) "
            "WHERE 'line.keywords' = ANY(matched_fields)"
        ).fetchall()
        assert [h[0] for h in hits] == [grp_db["a"]]
        # El trigger mantiene keywords_tsv al cambiar las keywords
        lid = conn.execute("SELECT id FROM research_line WHERE name = 'Proteinas zzlinea'").fetchone()[0]
        conn.execute("UPDATE research_line SET keywords = '{zzenzima}' WHERE id = %s", (lid,))
        assert conn.execute(
            "SELECT keywords_tsv @@ to_tsquery('simple', 'zzenzima') FROM research_line WHERE id = %s", (lid,)
        ).fetchone()[0]
        conn.execute("UPDATE research_line SET keywords = '{}' WHERE id = %s", (lid,))


@pytest.mark.db
def test_unit_filter_detail_and_university_units(gc, grp_db):
    base = {"q": "zzlinea", "city": "Ávila"}
    res = gc.get("/search", params=base | {"unit_id": grp_db["dept"]}).json()["results"]
    assert [r["group_id"] for r in res] == [grp_db["a"]]
    assert res[0]["unit_name"] == "Departamento zz" and res[0]["parent_unit_name"] == "Escuela zz"
    assert gc.get("/search", params=base | {"unit_id": 0}).status_code == 422
    g = gc.get(f"/groups/{grp_db['a']}").json()
    assert g["unit"]["name"] == "Departamento zz"
    assert g["unit"]["parent"] == {"id": grp_db["school"], "name": "Escuela zz", "type": "school"}
    assert gc.get(f"/groups/{grp_db['b']}").json()["unit"] is None
    assert g["projects"][0]["funder"] == "European Commission"
    kw = {ln["name"]: ln["keywords"] for ln in g["lines"]}
    assert kw["Riego eficiente zzlinea"] == ["zzqkeyword", "regadio"]
    units = {u["name"]: u for u in gc.get("/universities/GRPU/units").json()}
    assert units["Departamento zz"]["groups"] == 1 and units["Departamento zz"]["parent_unit_id"] == grp_db["school"]
    assert units["Escuela zz"]["groups"] == 0 and units["Escuela zz"]["parent_unit_id"] is None
    assert gc.get("/universities/NOPE/units").status_code == 404


@pytest.mark.db
def test_group_detail_publication_stats_and_capabilities(gc, grp_db):
    g = gc.get(f"/groups/{grp_db['a']}").json()
    assert g["publications_by_year"] == [{"year": 2020, "count": 1}, {"year": 2024, "count": 1}]
    assert {t["name"]: t["count"] for t in g["publication_topics"]} == {"Hidrologia": 2, "Riego": 2}
    assert g["citations"] == 10 and g["publications"][0]["topics"] == ["Hidrologia", "Riego"]
    assert g["capabilities"][0]["name"] == "Ensayos de riego zz" and g["capabilities"][0]["kind"] == "service"
    assert {r["full_name"]: r["n_publications"] for r in g["researchers"]} == {"Bea Sanz": 0, "Ana Ruiz": 1}
    assert any("OpenAlex" in n for n in g["coverage_notes"])
    b = gc.get(f"/groups/{grp_db['b']}").json()
    assert b["publications_by_year"] == [] and b["capabilities"] == [] and b["citations"] == 0


@pytest.mark.db
def test_university_stats_coverage(gc, grp_db):
    s = gc.get("/universities/GRPU/stats").json()
    cov = s["coverage"]
    assert cov["groups_with_researchers"] == 1 and cov["groups_with_publications"] == 1
    assert cov["researchers_with_publications"] == 1 and cov["capabilities"] == 1 and cov["opportunity_links"] == 1
    assert [y["year"] for y in s["publications_by_year"]] == [2020, 2024]
    assert any("50 %" in n for n in s["notes"])


def test_coverage_notes_known_limits():
    from backend.app.groups import coverage_notes

    assert "Granada" in coverage_notes("UGR", 0, 0)[0]
    assert "responsables" in coverage_notes("upv", 3, 0)[0]
    assert coverage_notes("UV", 0, 0) == []
