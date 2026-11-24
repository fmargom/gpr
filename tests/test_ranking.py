"""Motor de recomendación (SCRUM-46..49), búsqueda semántica (SCRUM-45) y embeddings del corpus (SCRUM-44)."""

from __future__ import annotations

import psycopg
import pytest
from fastapi.testclient import TestClient

from backend.app.config import Settings
from backend.app.embeddings import EmbeddingService, to_pgvector
from backend.app.main import create_app
from backend.app.ranking import (
    STRUCTURE_FACTOR,
    WEIGHTS,
    WEIGHTS_BASE_VERSION,
    Components,
    Profile,
    RankingWeights,
    activity_components,
    activity_raw,
    affinity_of,
    apply_structure,
    combine,
    completeness_component,
    lexical_component,
    location_component,
    rescale,
    structure_factor,
)

from .conftest import FakeEmbedder


def client_for(database_url, embedder=None) -> TestClient:
    settings = Settings(_env_file=None, app_env="test", database_url=database_url, embeddings_enabled=False)
    return TestClient(create_app(settings, embedder=embedder))


# --- variables y score (sin base de datos) ------------------------------------------------------
def test_weights_are_documented_and_sum_one():
    assert set(WEIGHTS) == {
        "semantic", "lexical", "skills", "location", "completeness", "activity", "opportunity_available",
        "capability_match",
    }  # fmt: skip
    assert sum(WEIGHTS.values()) == pytest.approx(1.0)
    assert WEIGHTS["activity"] == pytest.approx(0.02)  # SCRUM-110 (recalibrado en v7 con datos reales)
    assert WEIGHTS["opportunity_available"] == pytest.approx(0.0285)  # SCRUM-127 (× 0,95 en v6)
    assert WEIGHTS["capability_match"] == pytest.approx(0.10)  # SCRUM-128 (recalibrado en v7)
    assert WEIGHTS["semantic"] / WEIGHTS["lexical"] == pytest.approx(1.5)  # semántica : léxica = 3 : 2


def test_weights_can_be_overridden_by_environment():
    """SCRUM-50: pesos centralizados en RankingWeights, con override por variable de entorno."""
    assert RankingWeights.from_env({}) == RankingWeights() and RankingWeights().version == WEIGHTS_BASE_VERSION
    custom = RankingWeights.from_env({"GPR_RANK_W_SEMANTIC": "0.6", "GPR_RANK_STRUCTURE_FACTOR": "0.9"})
    assert custom.semantic == 0.6 and custom.lexical == 0.25545 and custom.structure_factor == 0.9
    assert custom.version.endswith("+custom")
    for bad in ({"GPR_RANK_W_LEXICAL": "-1"}, {"GPR_RANK_W_SKILLS": "abc"}, {"GPR_RANK_STRUCTURE_FACTOR": "1.5"}):
        with pytest.raises(ValueError):
            RankingWeights.from_env(bad)


def test_zero_weight_components_do_not_count():
    w = RankingWeights(semantic=0.45, lexical=0.30, completeness=0.1, activity=0).weights()
    score, contrib = combine(Components(semantic=1, lexical=0, completeness=1, activity=1), w)
    assert set(contrib) == {"semantic", "lexical", "completeness"}  # actividad (peso 0) no cuenta
    assert score == pytest.approx((0.45 + 0.1) / 0.85) and sum(contrib.values()) == pytest.approx(score)
    assert combine(Components(semantic=1, completeness=1))[1].keys() == {"semantic"}  # peso 0 por defecto
    assert completeness_component({"description": "x", "area": " ", "n_lines": 3}) == pytest.approx(0.4)


def test_activity_percentiles_and_coverage():
    """SCRUM-110: percentil dentro del lote; sin cobertura de la universidad la variable no aplica."""
    rows = [
        {"group_id": 1, "pub_score": 10.0, "proj_score": 1.0, "covered": True},
        {"group_id": 2, "pub_score": 2.0, "proj_score": 0.0, "covered": True},
        {"group_id": 3, "pub_score": 2.0, "proj_score": 0.0, "covered": True},
        {"group_id": 4, "pub_score": 0.0, "proj_score": 0.0, "covered": True},
        {"group_id": 5, "pub_score": 0.0, "proj_score": 0.0, "covered": False},
    ]
    act = activity_components(rows)
    assert act[1] == 1.0 and act[2] == act[3] == pytest.approx(2 / 3) and act[4] == 0 and act[5] is None
    assert activity_raw(1.0, 0.7) == pytest.approx(1.0 + 3 * 0.7)
    assert activity_components([]) == {}
    # None no penaliza: el peso de activity se reparte entre las demás
    assert combine(Components(semantic=0.8, lexical=0.8, activity=None))[0] == pytest.approx(0.8)
    assert combine(Components(semantic=0.8, lexical=0.8, activity=0))[0] < 0.8


def test_rescale_and_lexical_component_are_bounded():
    assert rescale(0.5, 0.78, 0.88) == 0 and rescale(0.95, 0.78, 0.88) == 1 and rescale(None, 0, 1) == 0
    assert rescale(0.83, 0.78, 0.88) == pytest.approx(0.5)
    assert lexical_component(0, None) == 0
    assert lexical_component(1.0, None) == pytest.approx(0.5)  # texto literal: s / (s + 1)
    assert lexical_component(2.99, 2) == 1 and 0 < lexical_component(1.2, 2) < 0.5  # 1 de 2 conceptos


def test_location_component_depends_on_preference_and_mobility():
    assert location_component("Madrid", None) is None
    assert location_component("Madrid", Profile()) is None  # sin preferencia: la variable no aplica
    assert location_component("Valencia", Profile(preferred_cities=["Valencia"])) == 1
    assert location_component("Madrid", Profile(preferred_cities=["Valencia"], mobility=True)) == 0.5
    assert location_component("Madrid", Profile(preferred_cities=["Valencia"])) == 0.25
    assert location_component("Madrid", Profile(preferred_cities=["Valencia"], mobility=False)) == 0


def test_combine_renormalises_weights_and_contributions_add_up():
    score, contrib = combine(Components(semantic=1.0, lexical=0.5))
    assert score == pytest.approx((0.45 * 1 + 0.30 * 0.5) / 0.75) and sum(contrib.values()) == pytest.approx(score)
    assert set(contrib) == {"semantic", "lexical"}  # sin perfil, skills y ubicación no cuentan
    full, contrib = combine(
        Components(semantic=1, lexical=1, skills=1, location=1, activity=1, opportunity_available=1, capability_match=1)
    )
    assert full == pytest.approx(1.0) and contrib == pytest.approx({k: v for k, v in WEIGHTS.items() if v > 0})
    assert combine(Components()) == (0.0, {})
    assert [affinity_of(x) for x in (0.7, 0.6, 0.5, 0.39)] == ["alta", "alta", "media", "baja"]


def test_structures_are_penalised_and_breakdown_still_adds_up():
    """SCRUM-109: institutos, departamentos y centros no deben tapar a los grupos con un encaje parecido."""
    assert structure_factor("group") == 1 and structure_factor(None) == 1
    assert all(structure_factor(t) == STRUCTURE_FACTOR < 1 for t in ("institute", "department", "centre", "other"))
    comp = Components(semantic=0.8, lexical=0.6)
    group = apply_structure(*combine(comp), structure_factor("group"))
    inst = apply_structure(*combine(Components(semantic=0.85, lexical=0.65)), structure_factor("institute"))
    assert group[0] > inst[0]  # el grupo pasa delante del instituto algo más afín
    assert sum(inst[1].values()) == pytest.approx(inst[0]) and set(inst[1]) == {"semantic", "lexical"}
    # una estructura claramente más afín sigue por delante
    assert apply_structure(*combine(Components(semantic=1, lexical=1)), STRUCTURE_FACTOR)[0] > group[0]


def test_explanation_flags_structures():
    from backend.app.ranking import Evidence, Ranked
    from backend.app.recommend import explain

    def ranked(group_type: str) -> Ranked:
        score, contrib = apply_structure(*combine(Components(semantic=1, lexical=1)), structure_factor(group_type))
        return Ranked(
            group_id=1, group_name="X", acronym=None, group_type=group_type, university_code="UPV",
            university_name="UPV", city="Valencia", official_url="https://x", score=score,
            components=Components(semantic=1, lexical=1), contributions=contrib,
            structure_factor=structure_factor(group_type), matched_fields=[],
            evidence=Evidence(source_url="https://x"),
        )  # fmt: skip

    assert "instituto" in explain(ranked("institute")) and "grupo concreto" in explain(ranked("institute"))
    assert "grupo concreto" not in explain(ranked("group"))


def test_embedding_service_states_and_vector_literal():
    assert EmbeddingService(enabled=False).get() is None
    assert EmbeddingService(enabled=False).state == "disabled"
    assert EmbeddingService(embedder=FakeEmbedder()).state == "ready"
    assert to_pgvector([0.5, -1, 0]) == "[0.500000,-1.000000,0.000000]"


def test_search_falls_back_to_lexical_mode_without_embeddings():
    with client_for(None) as c:  # sin BD: el modo pedido no cambia el error controlado
        assert c.get("/search", params={"q": "robots", "mode": "semantic"}).status_code == 503
        assert c.get("/search", params={"q": "robots", "mode": "otro"}).status_code == 422


# --- embeddings del corpus (SCRUM-44) -------------------------------------------------------------
@pytest.mark.db
def test_embed_is_complete_and_not_recomputed(embedded_db):
    from pipeline.embed import embed, model_tag

    with psycopg.connect(embedded_db) as conn:
        again = embed(conn, embedder=FakeEmbedder())
        missing = conn.execute("SELECT count(*) FROM research_line WHERE embedding IS NULL").fetchone()[0]
        tags = conn.execute("SELECT DISTINCT embedding_model FROM research_group").fetchall()
        assert again["research_line"]["calculados"] == 0 and again["research_group"]["calculados"] == 0
        assert missing == 0 and tags == [(model_tag(),)]
        # Solo se recalcula la fila cuyo texto cambia (y el grupo, que incluye los nombres de sus líneas)
        with conn.transaction(force_rollback=True):
            conn.execute(
                "UPDATE research_line SET name = name || ' y robots' WHERE id = (SELECT min(id) FROM research_line)"
            )
            changed = embed(conn, embedder=FakeEmbedder())
            assert changed["research_line"]["calculados"] == 1 and changed["research_group"]["calculados"] == 1


@pytest.mark.db
def test_embed_skips_lines_without_useful_text(embedded_db):
    from pipeline.embed import line_text

    assert line_text("·", None, ["empty"]) is None
    assert line_text("Biomecánica", "Més informació", ["placeholder_description"]) == "Biomecánica"
    assert line_text("Robots", "Robots móviles", []) == "Robots. Robots móviles"


# --- búsqueda semántica (SCRUM-45) ----------------------------------------------------------------
@pytest.mark.db
def test_search_semantic_groups_sql_returns_top_n_with_similarity(embedded_db):
    vec = to_pgvector(FakeEmbedder().encode(["gestión del agua"], kind="query")[0])
    with psycopg.connect(embedded_db) as conn:
        conn.execute("SET search_path = public, extensions")
        rows = conn.execute(
            "SELECT group_name, score, matched_lines, total_count FROM search_semantic_groups(%s::vector, NULL, NULL, 3)",
            (vec,),
        ).fetchall()
        filtered = conn.execute(
            "SELECT count(*) FROM search_semantic_groups(%s::vector, ARRAY['UC3M'], NULL, 50, 0, NULL, 0.5::real)",
            (vec,),
        ).fetchone()[0]
    assert len(rows) == 3 and rows[0][0] == "Instituto de Ingeniería Hídrica y Ambiental"
    assert rows[0][1] > 0.9 and rows[0][1] >= rows[1][1] >= rows[2][1]  # ordenado por similitud coseno
    assert rows[0][2] and {"line_id", "name", "score"} <= set(rows[0][2][0])
    assert filtered == 0  # ningún grupo de la UC3M del seed trata de agua


@pytest.mark.db
def test_search_endpoint_semantic_and_hybrid_modes(embedded_db):
    with client_for(embedded_db, embedder=FakeEmbedder()) as c:
        sem = c.get("/search", params={"q": "recursos hídricos", "mode": "semantic"}).json()
        hyb = c.get("/search", params={"q": "IIHA", "mode": "hybrid"}).json()
        lex = c.get("/search", params={"q": "recursos hídricos"}).json()
        uv = c.get("/search", params={"q": "aprendizaje automático", "mode": "hybrid", "university": "UC3M"}).json()
    assert (
        sem["mode"] == "semantic" and sem["results"][0]["group_name"] == "Instituto de Ingeniería Hídrica y Ambiental"
    )
    assert sem["results"][0]["matched_fields"] == ["semantic"] and 0 <= sem["results"][0]["score"] <= 1
    assert sem["results"][0]["matched_lines"][0]["match"] == "semantic"
    assert hyb["mode"] == "hybrid" and hyb["results"][0]["acronym"] == "IIHA"  # la sigla la encuentra la parte léxica
    assert lex["mode"] == "lexical"
    assert uv["results"] and {r["university_code"] for r in uv["results"]} == {"UC3M"}
    with client_for(embedded_db) as c:  # modelo no disponible: degrada a léxica y lo dice
        assert c.get("/search", params={"q": "recursos hídricos", "mode": "hybrid"}).json()["mode"] == "lexical"


# --- recomendador con perfil y evidencia (SCRUM-47, 48, 49) ------------------------------------
@pytest.mark.db
def test_recommend_returns_score_breakdown_and_evidence(embedded_db):
    with client_for(embedded_db, embedder=FakeEmbedder()) as c:
        body = c.post("/recommend", json={"q": "aprendizaje automático", "limit": 5}).json()
    assert body["mode"] == "hybrid" and body["weights_version"].startswith("w-") and body["weights"] == WEIGHTS
    for r in body["recommendations"]:
        assert 0 <= r["score"] <= 1
        assert sum(r["contributions"].values()) == pytest.approx(r["score"], abs=1e-3)
        assert r["components"]["skills"] is None and r["components"]["location"] is None  # sin perfil
        assert r["evidence"]["source_url"] == r["official_url"] and r["official_url"].startswith("https://")
        assert r["evidence"]["lines"], "toda recomendación lleva las líneas que la justifican"
    scores = [r["score"] for r in body["recommendations"]]
    assert scores == sorted(scores, reverse=True)


@pytest.mark.db
def test_profile_changes_the_order_coherently(embedded_db):
    """Misma consulta, perfiles distintos (SCRUM-48): la ciudad preferida y las skills reordenan el resultado."""
    q = {"q": "aprendizaje automático", "limit": 10}
    with client_for(embedded_db, embedder=FakeEmbedder()) as c:
        base = c.post("/recommend", json=q).json()["recommendations"]
        madrid = c.post("/recommend", json=q | {"preferred_city": ["Madrid"], "mobility": False}).json()
        valencia = c.post("/recommend", json=q | {"preferred_city": ["Valencia"], "mobility": False}).json()
        skilled = c.post("/recommend", json=q | {"skills": ["neuroimagen"]}).json()["recommendations"]
    assert {r["group_id"] for r in base} == {r["group_id"] for r in madrid["recommendations"]}  # reordena, no filtra
    assert madrid["recommendations"][0]["city"] == "Madrid"

    def first(recs, city):
        return next(i for i, r in enumerate(recs) if r["city"] == city)

    # Con el factor de estructuras (SCRUM-109) el 1.º de Valencia puede ser un grupo de otra ciudad, pero la
    # preferencia nunca empeora la posición del mejor resultado de Valencia y le da location == 1.
    v_recs = valencia["recommendations"]
    assert first(v_recs, "Valencia") <= first(base, "Valencia")
    assert v_recs[first(v_recs, "Valencia")]["components"]["location"] == 1
    top = madrid["recommendations"][0]
    assert top["components"]["location"] == 1 and top["evidence"]["location"] == {
        "city": "Madrid", "preferred": True, "mobility": False,
    }  # fmt: skip
    assert "tu ciudad preferida" in top["explanation"]
    away = next(r for r in madrid["recommendations"] if r["city"] == "Valencia")
    assert away["components"]["location"] == 0 and "fuera de tu ciudad preferida" in away["explanation"]
    # una skill que solo aparece en un grupo sube ese grupo respecto al orden sin perfil
    rank_of = lambda recs, name: next(i for i, r in enumerate(recs) if r["group_name"] == name)  # noqa: E731
    neuro = "Grupo de Neurociencia Cognitiva y Conducta"
    if any(r["group_name"] == neuro for r in base):
        assert rank_of(skilled, neuro) <= rank_of(base, neuro)
    matched = [s for r in skilled for s in r["evidence"]["skills"] if s["matched"]]
    assert all(s["skill"] == "neuroimagen" and s["line"] for s in matched)


def test_opportunity_available_decays_with_deadline():
    """SCRUM-127: 1 con un plazo razonable, menos si cierra ya o queda muy lejos; None sin datos de oportunidades."""
    from backend.app.ranking import deadline_factor, opportunity_components

    assert deadline_factor(30) == 1 and deadline_factor(120) == 1
    assert deadline_factor(0) == pytest.approx(0.4) and 0.4 < deadline_factor(7) < 1
    assert 0.5 < deadline_factor(200) < 1 and deadline_factor(2000) == pytest.approx(0.5)
    assert deadline_factor(None) == pytest.approx(0.7) and deadline_factor(-1) == 0
    rows = [
        {"group_id": 1, "status": "open", "days": 3},
        {"group_id": 1, "status": "open", "days": 40},
        {"group_id": 2, "status": "upcoming", "days": 40},
    ]
    assert opportunity_components([1, 2, 3], rows, True) == {1: 1.0, 2: pytest.approx(0.8), 3: 0.0}
    assert opportunity_components([1, 2], rows, False) == {1: None, 2: None}
    # None no penaliza; 0 resta un poco (peso prudente)
    assert combine(Components(semantic=0.8, lexical=0.8, opportunity_available=None))[0] == pytest.approx(0.8)
    assert 0.76 < combine(Components(semantic=0.8, lexical=0.8, opportunity_available=0))[0] < 0.8


# --- capacidades (SCRUM-128) ---------------------------------------------------------------------
def test_capability_components_take_best_match_and_build_evidence():
    from backend.app.ranking import capability_components

    def row(gid, cid, sim, lex, name="c"):
        return {"group_id": gid, "capability_id": cid, "name": f"{name}{cid}", "kind": "service",
                "source_url": "https://x.org", "sim": sim, "lex_rank": lex}  # fmt: skip

    rows = [row(1, 1, 0.80, 0), row(1, 2, 0.90, 0), row(1, 3, 0.70, 0.1), row(2, 4, 0.70, 0), row(3, 5, None, 0)]
    value, hits = capability_components(rows)
    assert value[1] == 1.0  # 0,90 ≥ SEM_HIGH: máximo
    assert value[2] == 0.0 and value[3] == 0.0  # tiene capacidades, ninguna encaja: 0 (no None)
    assert [c.capability_id for c in hits[1]] == [3, 2, 1]  # primero la léxica, luego por similitud
    assert hits[1][0].match == "lexical" and hits[1][1].match == "semantic"
    assert 2 not in hits  # similitud < SEM_LOW: no es evidencia
    # Sin capacidades la variable no aplica y su peso se reparte
    score, contrib = combine(Components(semantic=1.0, lexical=1.0, capability_match=None))
    assert "capability_match" not in contrib and score == pytest.approx(1.0)


@pytest.mark.db
def test_capabilities_are_embedded_and_reach_recommend(embedded_db):
    with psycopg.connect(embedded_db) as conn:
        n, with_emb = conn.execute(
            "SELECT count(*), count(c.embedding) FROM capability c JOIN research_group g ON g.id = c.group_id "
            "WHERE g.external_id LIKE 'SEED-%'"
        ).fetchone()
    assert n == 4 and with_emb == 4  # pipeline.embed también vectoriza las capacidades
    with client_for(embedded_db, embedder=FakeEmbedder()) as c:
        body = c.post("/recommend", json={"q": "calidad del agua", "limit": 10}).json()
    by_name = {r["group_name"]: r for r in body["recommendations"]}
    water = by_name["Instituto de Ingeniería Hídrica y Ambiental"]
    assert water["components"]["capability_match"] > 0.5
    assert water["evidence"]["capabilities"][0]["name"] == "Análisis de calidad de aguas"
    assert water["evidence"]["capabilities"][0]["source_url"].startswith("https://example.org/seed/")
    others = [r for r in body["recommendations"] if r["group_name"] != water["group_name"]]
    assert all(r["components"]["capability_match"] is None for r in others if r["acronym"] != "SICD")
    assert all("capability_match" not in r["contributions"] for r in others if r["acronym"] != "SICD")
