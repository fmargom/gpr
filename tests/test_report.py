"""Informe narrativo (SCRUM-81, 83, 84) y su coherencia y trazabilidad (SCRUM-91)."""

from __future__ import annotations

import pytest

from backend.app.report import SECTION_ORDER, validate_text
from connectors.models import known_universities

from .conftest import FakeEmbedder
from .test_chat import FakeLLM, client_for

REQUEST = {
    "query": "aprendizaje automático",
    "concepts": [["aprendizaje automático", "machine learning"]],
    "profile": {
        "interest_area": "aprendizaje automático",
        "education": "ingeniería informática",
        "skills": ["Python"],
        "location": "Madrid",
        "preferred_cities": ["Madrid"],
        "mobility": True,
        "goal": "doctorado",
    },
}


def _report(db, llm=None, body=REQUEST):
    with client_for(db, llm=llm, embedder=FakeEmbedder()) as c:
        r = c.post("/report", json=body)
    assert r.status_code == 200, r.text
    return r.json()


def test_report_validation_and_controlled_errors():
    with client_for(None) as c:
        assert c.post("/report", json={}).status_code == 422
        assert c.post("/report", json={"query": "x"}).status_code == 422
        assert c.post("/report", json=REQUEST | {"concepts": [["a"]] * 4}).status_code == 422
        assert c.post("/report", json=REQUEST).status_code == 503


@pytest.mark.db
def test_report_contract_sections_alternatives_and_sources(embedded_db):
    rep = _report(embedded_db)
    assert rep["status"] == "ok" and rep["traceability"]["narrative"] == "template"
    assert [s["id"] for s in rep["sections"]] == list(SECTION_ORDER)
    assert {s["id"]: s["chart"] for s in rep["sections"]} == {
        "profile": None, "recommendation": "affinity", "alternatives": "tradeoff", "location": "map",
        "impact": "sdg", "next_steps": None,
    }  # fmt: skip
    alts = rep["alternatives"]
    assert 1 <= len(alts) <= 5 and [a["n"] for a in alts] == list(range(1, len(alts) + 1))
    assert rep["profile"] == REQUEST["profile"]
    # Fuentes: una por alternativa, con la URL oficial; cada sección cita solo alternativas reales
    assert [(s["n"], s["url"]) for s in rep["sources"]] == [(a["n"], a["official_url"]) for a in alts]
    for section in rep["sections"]:
        assert not validate_text(section["body"], [_Alt(a) for a in alts], str(rep))
        assert {s["n"] for s in section["sources"]} <= {a["n"] for a in alts}
    assert rep["sections"][1]["sources"][0]["n"] == 1  # la recomendación principal cita la alternativa 1
    for a in alts:
        assert a["tradeoff"] and a["retrieved_at"] and a["n_lines"] >= 1
        assert set(a["criteria"]) == {"topic", "skills", "location", "breadth", "team", "impact"}


@pytest.mark.db
def test_report_charts_match_the_ranking(embedded_db):
    """SCRUM-91: las gráficas salen de las mismas alternativas, en el mismo orden y con los mismos valores."""
    rep = _report(embedded_db)
    alts, charts = rep["alternatives"], rep["charts"]
    scores = [a["score"] for a in alts]
    assert scores == sorted(scores, reverse=True)
    aff = charts["affinity"]
    assert [(g["n"], g["group_id"], g["score"]) for g in aff["groups"]] == [
        (a["n"], a["group_id"], a["score"]) for a in alts
    ]
    assert sum(c["weight"] for c in aff["components"]) == pytest.approx(1.0, abs=1e-3)
    for g in aff["groups"]:
        assert sum(g["contributions"].values()) == pytest.approx(g["score"], abs=1e-3)
        # `activity` puede no aplicar (None) a grupos de universidades sin cobertura (SCRUM-110)
        assert set(g["contributions"]) <= {c["key"] for c in aff["components"]}
        # `capability_match` no aplica a grupos sin capacidades (SCRUM-128)
        assert {c["key"] for c in aff["components"]} - set(g["contributions"]) <= {"activity", "capability_match"}
    trade = charts["tradeoff"]
    assert [s["group_id"] for s in trade["series"]] == [a["group_id"] for a in alts]
    keys = [c["key"] for c in trade["criteria"]]
    for s, a in zip(trade["series"], alts, strict=True):
        assert s["values"] == {k: a["criteria"][k] for k in keys}
        assert all(v is None or 0 <= v <= 1 for v in s["values"].values())
    placed = {g["group_id"]: u for u in charts["map"]["universities"] for g in u["groups"]}
    assert set(placed) == {a["group_id"] for a in alts}
    for a in alts:
        u = placed[a["group_id"]]
        assert u["code"] == a["university_code"] and u["city"] == a["city"] and u["latitude"] and u["longitude"]
        assert u["preferred"] is (a["city"] == "Madrid")
    codes = {u["code"] for u in charts["map"]["universities"]}
    assert {a["university_code"] for a in alts} <= codes <= known_universities()  # crece con cada conector nuevo
    sdg_groups = {(g["sdg"], x["group_id"], x["lines"]) for g in charts["sdg"]["goals"] for x in g["groups"]}
    assert sdg_groups == {(s["sdg"], a["group_id"], s["lines"]) for a in alts for s in a["sdgs"]}


@pytest.mark.db
def test_report_keeps_valid_llm_sections_and_replaces_invented_ones(embedded_db):
    base = _report(embedded_db)
    top = base["alternatives"][0]
    good = f"Te recomendamos **{top['group_name']}** [1], con una afinidad del {round(100 * top['score'])} %."
    narrative = {
        "title": "Tu camino en aprendizaje automático",
        "summary": good,
        "profile": "Eres ingeniera informática y buscas un doctorado.",
        "recommendation": good,
        "alternatives": "También destaca el **Instituto Inventado de Marte** [1].",  # grupo que no existe
        "location": "Consulta https://grupo-falso.example.org para más datos.",  # URL escrita por el LLM
        "impact": "Este grupo ha publicado 987 artículos sobre los ODS.",  # cifra que no está en los datos
        "next_steps": f"Revisa la ficha oficial de **{top['group_name']}** [9].",  # cita inexistente
        "tradeoffs": [{"n": 1, "text": "Ganas afinidad temática."}, {"n": 42, "text": "No existe."}],
    }
    rep = _report(embedded_db, llm=FakeLLM(narrative=narrative))
    written = {s["id"]: s["written_by"] for s in rep["sections"]}
    assert written == {
        "profile": "llm", "recommendation": "llm", "alternatives": "template", "location": "template",
        "impact": "template", "next_steps": "template",
    }  # fmt: skip
    text = " ".join(s["body"] for s in rep["sections"])
    assert "Marte" not in text and "grupo-falso" not in text and "987" not in text and "[9]" not in text
    assert rep["title"] == narrative["title"] and rep["traceability"]["narrative"] == "mixed"
    assert rep["alternatives"][0]["tradeoff"] == "Ganas afinidad temática."
    # el LLM no cambia ni el orden ni los números
    assert [a["group_id"] for a in rep["alternatives"]] == [a["group_id"] for a in base["alternatives"]]
    assert rep["charts"] == base["charts"]


@pytest.mark.db
def test_report_without_results_recommends_nothing(embedded_db):
    rep = _report(embedded_db, body={"query": "astrología zodiacal", "concepts": [["astrología"]]})
    assert rep["status"] == "no_results" and rep["alternatives"] == [] and rep["sources"] == []
    assert rep["charts"]["affinity"]["groups"] == [] and rep["charts"]["tradeoff"]["series"] == []
    assert rep["suggestions"] and "no te recomendamos ninguno" in rep["sections"][0]["body"]


class _Alt:
    """Vista mínima de una alternativa para reutilizar validate_text sobre el JSON de la respuesta."""

    def __init__(self, data: dict):
        self.n, self.group_name, self.acronym = data["n"], data["group_name"], data["acronym"]
