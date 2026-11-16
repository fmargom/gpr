"""Endpoints /recommend y /chat (SCRUM-59), cliente Gemini (SCRUM-51) y search_concepts."""

from __future__ import annotations

import json

import httpx
import psycopg
import pytest
from fastapi.testclient import TestClient

from backend.app.config import Settings
from backend.app.llm import GeminiClient, LLMError
from backend.app.main import create_app


class FakeLLM:
    """Sustituye a GeminiClient: devuelve una interpretación fija y registra las llamadas."""

    def __init__(
        self, concepts=None, universities=None, on_topic=True, fail=False, reply="Te recomiendo estos.",
        profile=None, wants_report=False, suggestions=None, language="es", narrative=None,
    ):  # fmt: skip
        self.interpretation = {
            "concepts": concepts or [],
            "universities": universities or [],
            "on_topic": on_topic,
            "profile": profile or {},
            "wants_report": wants_report,
            "language": language,
            "suggestions": suggestions or [],
        }
        self.fail, self.reply, self.narrative, self.calls = fail, reply, narrative, []

    def generate(self, system, messages, *, schema=None, **_):
        from backend.app.chat import INTERPRET_SCHEMA

        self.calls.append({"system": system, "messages": messages, "schema": schema})
        if self.fail:
            raise LLMError("simulado")
        if schema is INTERPRET_SCHEMA:
            return self.interpretation
        if schema is not None:  # relato del informe
            if self.narrative is None:
                raise LLMError("sin relato simulado")
            return self.narrative
        return self.reply

    def close(self):
        pass


def client_for(database_url, llm=None, embedder=None) -> TestClient:
    settings = Settings(
        _env_file=None, app_env="test", database_url=database_url, gemini_api_key=None, embeddings_enabled=False
    )
    return TestClient(create_app(settings, llm=llm, embedder=embedder))


USER = {"role": "user", "content": "aprendizaje automático para salud"}


# --- validación y errores controlados (sin base de datos) ----------------------------------------
@pytest.mark.parametrize(
    "body",
    [
        {},
        {"messages": []},
        {"messages": [{"role": "user", "content": ""}]},
        {"messages": [{"role": "user", "content": "   "}]},
        {"messages": [{"role": "user", "content": "x" * 2001}]},
        {"messages": [{"role": "system", "content": "hola"}]},
        {"messages": [USER, {"role": "assistant", "content": "respuesta"}]},  # el último debe ser del usuario
        {"messages": [USER] * 21},
    ],
)
def test_chat_validation_errors(body):
    with client_for(None) as c:
        assert c.post("/chat", json=body).status_code == 422


@pytest.mark.parametrize(
    "body",
    [{}, {"q": "a"}, {"q": "x" * 501}, {"q": "robótica", "university": ["UGR"]}, {"q": "robótica", "limit": 0}],
)
def test_recommend_validation_errors(body):
    with client_for(None) as c:
        assert c.post("/recommend", json=body).status_code == 422


def test_chat_and_recommend_without_db_are_controlled_503():
    with client_for(None, llm=FakeLLM(concepts=[{"terms": ["agua"]}])) as c:
        chat = c.post("/chat", json={"messages": [USER]})
        rec = c.post("/recommend", json={"q": "agua"})
    assert chat.status_code == rec.status_code == 503
    assert chat.json() == {"detail": "Base de datos no disponible"}


# --- cliente Gemini con transporte simulado --------------------------------------------------------
def _gemini(handler, **overrides) -> GeminiClient:
    settings = Settings(
        _env_file=None, gemini_api_key="test-key", gemini_model="m1", gemini_fallback_model="m2", **overrides
    )
    return GeminiClient(settings, transport=httpx.MockTransport(handler))


def _ok(text):
    return httpx.Response(200, json={"candidates": [{"content": {"parts": [{"text": text}]}}]})


def test_gemini_parses_json_and_sends_key_in_header(monkeypatch):
    monkeypatch.setattr("backend.app.llm.time.sleep", lambda s: None)
    seen = {}

    def handler(req: httpx.Request):
        seen["key"], seen["url"], seen["body"] = req.headers["x-goog-api-key"], str(req.url), json.loads(req.content)
        return _ok('{"concepts": [], "universities": [], "on_topic": false}')

    out = _gemini(handler).generate(
        "sys", [USER, {"role": "assistant", "content": "a"}, USER], schema={"type": "OBJECT"}
    )
    assert out == {"concepts": [], "universities": [], "on_topic": False}
    assert seen["key"] == "test-key" and "key=" not in seen["url"]  # la clave nunca va en la URL
    assert [c["role"] for c in seen["body"]["contents"]] == ["user", "model", "user"]
    assert seen["body"]["generationConfig"]["responseMimeType"] == "application/json"


def test_gemini_retries_then_falls_back_to_second_model(monkeypatch):
    monkeypatch.setattr("backend.app.llm.time.sleep", lambda s: None)
    calls = []

    def handler(req):
        calls.append(req.url.path.split("/")[-1])
        return httpx.Response(503) if "m1" in req.url.path else _ok("hola")

    assert _gemini(handler).generate("sys", [USER]) == "hola"
    assert calls == ["m1:generateContent", "m1:generateContent", "m2:generateContent"]


def test_gemini_errors_become_llm_error(monkeypatch):
    monkeypatch.setattr("backend.app.llm.time.sleep", lambda s: None)

    def boom(req):
        raise httpx.ReadTimeout("lento", request=req)

    with pytest.raises(LLMError, match="m1: ReadTimeout; m2: ReadTimeout"):
        _gemini(boom).generate("sys", [USER])
    with pytest.raises(LLMError, match="HTTP 400"):
        _gemini(lambda req: httpx.Response(400)).generate("sys", [USER])
    with pytest.raises(LLMError, match="JSON inválido"):
        _gemini(lambda req: _ok("no es json")).generate("sys", [USER], schema={"type": "OBJECT"})
    with pytest.raises(LLMError):
        GeminiClient(Settings(_env_file=None, gemini_api_key=None))


# --- integración con PostgreSQL (seed sintético) --------------------------------------------------
@pytest.mark.db
def test_search_concepts_prefers_groups_covering_all_concepts(seeded_db):
    concepts = json.dumps([["aprendizaje automático", "machine learning"], ["salud", "health"]])
    with psycopg.connect(seeded_db) as conn:
        rows = conn.execute(
            "SELECT group_name, concepts_matched, score FROM search_concepts(%s::jsonb, NULL, NULL, 10)", (concepts,)
        ).fetchall()
        cooc = conn.execute(
            "SELECT group_name, cooccurrence FROM search_concepts(%s::jsonb) LIMIT 1",
            (json.dumps([["minería de datos"], ["salud"]]),),
        ).fetchone()
        short = conn.execute("SELECT gpr_term_tsquery('IA'), gpr_term_tsquery('tráfico aéreo')::text").fetchone()
    assert rows[0][0] == "Grupo de Sistemas Inteligentes y Ciencia de Datos" and rows[0][1] == 2
    assert all(r[1] == 1 for r in rows[1:])  # el resto solo cubre un concepto
    assert int(rows[0][2]) == 2  # la parte entera del score = conceptos cubiertos
    assert cooc == ("Grupo de Sistemas Inteligentes y Ciencia de Datos", True)  # «Minería de datos en salud»
    assert short[0] is None and short[1] == "'trafico':* & 'aereo':*"


@pytest.mark.db
def test_recommend_returns_evidence_affinity_and_source(seeded_db):
    with client_for(seeded_db) as c:
        r = c.post("/recommend", json={"q": "Visión por computador", "limit": 3})
    assert r.status_code == 200
    body = r.json()
    top = body["recommendations"][0]
    assert body["mode"] == "lexical" and body["total"] >= 1
    assert top["group_name"] == "Instituto de Sistemas Inteligentes Aplicados"
    assert top["affinity"] == "alta"
    assert "Visión por computador industrial" in top["explanation"]
    assert top["tags"][0] == "Visión por computador industrial"
    assert top["official_url"].startswith("https://")


@pytest.mark.db
def test_chat_with_llm_uses_concepts_and_grounds_reply(seeded_db):
    llm = FakeLLM(concepts=[{"terms": ["aprendizaje automático"]}, {"terms": ["salud"]}])
    with client_for(seeded_db, llm=llm) as c:
        r = c.post("/chat", json={"messages": [USER]})
    assert r.status_code == 200
    body = r.json()
    assert body["mode"] == "llm" and body["reply"] == "Te recomiendo estos."
    assert body["recommendations"][0]["group_name"] == "Grupo de Sistemas Inteligentes y Ciencia de Datos"
    assert body["search_query"] == "(aprendizaje automático) + (salud)"
    # 2 llamadas: interpretar (JSON) y redactar; la segunda recibe SOLO los resultados del recomendador
    assert [call["schema"] is not None for call in llm.calls] == [True, False]
    context = json.loads(llm.calls[1]["messages"][-1]["content"])
    assert (
        context["RESULTADOS"][0] | {"n": 1, "grupo": "Grupo de Sistemas Inteligentes y Ciencia de Datos"}
        == (context["RESULTADOS"][0])
    )
    assert body["sources"][0]["url"] == body["recommendations"][0]["official_url"]
    assert body["status"] == "ok" and body["report_ready"] is False


@pytest.mark.db
def test_chat_degrades_without_llm(seeded_db):
    for llm in (None, FakeLLM(fail=True)):
        with client_for(seeded_db, llm=llm) as c:
            r = c.post("/chat", json={"messages": [{"role": "user", "content": "visión por computador"}]})
        assert r.status_code == 200
        body = r.json()
        assert body["mode"] == "lexical"
        assert body["recommendations"][0]["group_name"] == "Instituto de Sistemas Inteligentes Aplicados"
        assert body["reply"].startswith("He encontrado")


@pytest.mark.db
def test_chat_off_topic_does_not_search(seeded_db):
    llm = FakeLLM(on_topic=False, reply="Puedo ayudarte a encontrar grupos de investigación.")
    with client_for(seeded_db, llm=llm) as c:
        body = c.post("/chat", json={"messages": [{"role": "user", "content": "hola, ¿quién eres?"}]}).json()
    assert body["recommendations"] == [] and body["mode"] == "llm"


# --- Sprint 2: perfil (SCRUM-52), fuentes (SCRUM-53), sin resultados (SCRUM-55) e informe (SCRUM-82) ---------
def test_profile_missing_fields_are_null_and_not_invented():
    from backend.app.chat import ground_profile, interpret, missing_fields
    from backend.app.ranking import Profile

    llm = FakeLLM(
        concepts=[{"terms": ["robótica"]}],
        profile={
            "interest_area": "robótica", "education": "null", "skills": ["Python", "python", "Rust"],
            "location": "Valencia", "preferred_cities": ["Valencia", "Sevilla"], "mobility": None, "goal": "",
        },
    )  # fmt: skip
    msgs = [{"role": "user", "content": "Me interesa la robótica, sé Python y vivo en Valencia"}]
    profile = interpret(llm, msgs).profile
    assert profile.education is None and profile.goal is None and profile.mobility is None
    assert profile.skills == ["Python"]  # sin repetidos y sin «Rust», que el usuario no ha dicho
    assert profile.preferred_cities == ["Valencia"]
    assert missing_fields(profile) == ["education", "goal"]
    # una titulación que el usuario no ha mencionado se descarta
    invented = ground_profile(Profile(interest_area="robótica", education="Doctor en Medicina"), "me gusta la robótica")
    assert invented.education is None and invented.interest_area == "robótica"


def test_interpret_rejects_malformed_output():
    from backend.app.chat import interpret

    llm = FakeLLM(profile={"skills": "no es una lista válida", "mobility": {"x": 1}})
    with pytest.raises(LLMError):
        interpret(llm, [USER])


def test_validate_reply_only_accepts_retrieved_entities():
    from backend.app.chat import validate_reply
    from backend.app.ranking import Components, Evidence
    from backend.app.recommend import Recommendation

    rec = Recommendation(
        group_id=1, group_name="Grupo de Robótica Móvil", acronym="GRM", group_type="group", university_code="UPV",
        university_name="UPV", city="Valencia", official_url="https://example.org/g/1", score=0.7, affinity="alta",
        components=Components(lexical=0.7), contributions={"lexical": 0.7}, explanation="x", tags=[],
        matched_fields=[], matched_lines=[], evidence=Evidence(source_url="https://example.org/g/1"),
    )  # fmt: skip
    assert validate_reply("Te recomiendo el **Grupo de Robótica Móvil** [1].", [rec]) == []
    assert validate_reply("Encaja el **GRM** [1].", [rec]) == []
    assert validate_reply("Mira https://example.org/g/1", [rec])  # URL escrita a mano
    assert validate_reply("También el grupo [2].", [rec])  # cita que no existe
    assert validate_reply("Prueba con el **Instituto Inventado de Drones** [1].", [rec])  # grupo no recuperado
    assert validate_reply("No hay grupos, pero existe **Otro Grupo**.", [])


@pytest.mark.db
def test_chat_discards_ungrounded_reply_and_keeps_sources(seeded_db):
    llm = FakeLLM(concepts=[{"terms": ["visión por computador"]}], reply="Te recomiendo el **Grupo Fantasma** [9].")
    with client_for(seeded_db, llm=llm) as c:
        body = c.post("/chat", json={"messages": [{"role": "user", "content": "visión por computador"}]}).json()
    assert "Fantasma" not in body["reply"] and body["reply"].startswith("He encontrado")
    assert "**Instituto de Sistemas Inteligentes Aplicados** [1]" in body["reply"]
    assert [s["n"] for s in body["sources"]] == list(range(1, len(body["recommendations"]) + 1))
    assert all(s["url"].startswith("https://") for s in body["sources"])


@pytest.mark.db
def test_chat_without_results_does_not_invent_and_suggests(seeded_db):
    llm = FakeLLM(concepts=[{"terms": ["astrología"]}], reply="No he encontrado grupos.", suggestions=["Astronomía"])
    with client_for(seeded_db, llm=llm) as c:
        body = c.post("/chat", json={"messages": [{"role": "user", "content": "astrología zodiacal"}]}).json()
    assert body["status"] == "no_results" and body["recommendations"] == [] and body["sources"] == []
    assert body["suggestions"] == ["Astronomía"] and body["report_ready"] is False
    # sin LLM: la plantilla tampoco propone grupos y da sugerencias por defecto
    with client_for(seeded_db) as c:
        body = c.post("/chat", json={"messages": [{"role": "user", "content": "astrología zodiacal"}]}).json()
    assert body["status"] == "no_results" and "no te recomiendo ninguno" in body["reply"]
    assert len(body["suggestions"]) >= 2


@pytest.mark.db
def test_chat_off_topic_returns_suggestions(seeded_db):
    llm = FakeLLM(on_topic=False, reply="Puedo recomendarte grupos.")
    with client_for(seeded_db, llm=llm) as c:
        body = c.post("/chat", json={"messages": [{"role": "user", "content": "receta de paella"}]}).json()
    assert body["status"] == "off_topic" and body["recommendations"] == [] and body["suggestions"]


@pytest.mark.db
def test_chat_report_ready_when_profile_is_sufficient(seeded_db):
    text = "Quiero investigar en visión por computador; soy ingeniera informática y sé Python"
    base = {"interest_area": "visión por computador", "skills": [], "preferred_cities": []}
    partial = FakeLLM(concepts=[{"terms": ["visión por computador"]}], profile=base | {"skills": ["Python"]})
    full = FakeLLM(
        concepts=[{"terms": ["visión por computador"]}],
        profile=base | {"skills": ["Python"], "education": "ingeniera informática"},
    )
    asked = FakeLLM(concepts=[{"terms": ["visión por computador"]}], profile=base, wants_report=True)
    out = {}
    for name, llm in (("partial", partial), ("full", full), ("asked", asked)):
        with client_for(seeded_db, llm=llm) as c:
            out[name] = c.post("/chat", json={"messages": [{"role": "user", "content": text}]}).json()
    assert out["partial"]["report_ready"] is False and out["partial"]["report_request"] is None
    assert out["partial"]["missing_fields"] == ["education", "location", "goal"]
    assert json.loads(partial.calls[1]["messages"][-1]["content"])["ESTADO"]["falta"] == ["formación o titulación"]
    assert out["full"]["report_ready"] is True
    assert out["full"]["report_request"]["profile"]["education"] == "ingeniera informática"
    assert out["full"]["report_request"]["concepts"] == [["visión por computador"]]
    assert json.loads(full.calls[1]["messages"][-1]["content"])["ESTADO"] == {
        "fuera_de_tema": False, "falta": [], "informe_listo": True,
    }  # fmt: skip
    assert out["asked"]["report_ready"] is True  # petición expresa del informe
