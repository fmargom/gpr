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


# --- SCRUM-146: cada caída a plantilla deja el motivo en el log --------------------------------------
def _narrative_alts():
    from types import SimpleNamespace

    from backend.app.report import Alternative

    evidence = SimpleNamespace(lines=[], skills=[])
    return [
        Alternative.model_construct(
            n=n,
            group_name=name,
            acronym=None,
            university_name="UPV",
            university_code="UPV",
            city="Valencia",
            affinity="alta",
            score=0.7,
            evidence=evidence,
            n_lines=3,
            n_researchers=None,
            sdgs=[],
            pros=[],
            cons=[],
            tradeoff="t",
            papers=[],
            people=[],
        )  # fmt: skip
        for n, name in ((1, "Grupo Alfa"), (2, "Grupo Beta"))
    ]


def _good_narrative():
    good = "Te recomendamos **Grupo Alfa** [1], con una afinidad del 70 %."
    return {
        "title": "Tu orientación", "summary": good, **{k: good for k in SECTION_ORDER},
        "tradeoffs": [{"n": 2, "text": "Ganas cercanía."}, {"n": 9, "text": "No existe."}],
    }  # fmt: skip


def test_narrative_logs_llm_error(caplog):
    from backend.app.llm import LLMError
    from backend.app.report import Profile, write_narrative

    class Failing:
        def generate(self, *a, **k):
            raise LLMError("gemini-x: JSON inválido (finishReason=MAX_TOKENS)")

    out = write_narrative(Failing(), Profile(), _narrative_alts(), "es")
    assert all(author == "template" for _, author in out["sections"].values())
    assert "MAX_TOKENS" in caplog.text and "plantilla completa" in caplog.text


def test_narrative_accepts_cite_inside_bold_and_logs_rejections(caplog):
    from backend.app.report import Profile, write_narrative

    data = _good_narrative() | {"impact": "**Grupo Alfa [1]** trabaja en ODS.", "location": "Hay 987 sedes."}
    llm = FakeLLM(narrative=data)
    out = write_narrative(llm, Profile(), _narrative_alts(), "es")
    authors = {k: a for k, (_, a) in out["sections"].items()}
    assert authors["impact"] == "llm" and authors["location"] == "template"
    assert out["tradeoffs"] == {2: "Ganas cercanía."}
    assert "sección location descartada" in caplog.text and "987" in caplog.text
    assert "trade-off 9 descartado" in caplog.text


def test_gemini_reports_provider_error_and_finish_reason(monkeypatch):
    import httpx

    from backend.app.config import Settings
    from backend.app.llm import GeminiProvider, LLMError

    monkeypatch.setattr("backend.app.llm.time.sleep", lambda s: None)
    responses = iter(
        [
            httpx.Response(400, json={"error": {"message": "Invalid JSON payload: responseSchema"}}),
            httpx.Response(
                200, json={"candidates": [{"finishReason": "MAX_TOKENS", "content": {"parts": [{"text": '{"a'}]}}]}
            ),
        ]
    )  # fmt: skip
    settings = Settings(gemini_api_key="k", gemini_model="m1", gemini_fallback_model="m2")
    llm = GeminiProvider(settings, transport=httpx.MockTransport(lambda r: next(responses)))
    with pytest.raises(LLMError) as exc:
        llm.generate("s", [{"role": "user", "content": "x"}], schema={"type": "OBJECT"})
    assert "HTTP 400 (Invalid JSON payload" in str(exc.value)
    assert "JSON inválido (finishReason=MAX_TOKENS)" in str(exc.value)
