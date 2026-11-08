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

    def __init__(self, concepts=None, universities=None, on_topic=True, fail=False, reply="Te recomiendo estos."):
        self.interpretation = {"concepts": concepts or [], "universities": universities or [], "on_topic": on_topic}
        self.fail, self.reply, self.calls = fail, reply, []

    def generate(self, system, messages, *, schema=None, **_):
        self.calls.append({"system": system, "messages": messages, "schema": schema})
        if self.fail:
            raise LLMError("simulado")
        return self.interpretation if schema else self.reply

    def close(self):
        pass


def client_for(database_url, llm=None) -> TestClient:
    settings = Settings(_env_file=None, app_env="test", database_url=database_url, gemini_api_key=None)
    return TestClient(create_app(settings, llm=llm))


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
    context = llm.calls[1]["messages"][-1]["content"]
    assert context.startswith("RESULTADOS") and "Grupo de Sistemas Inteligentes y Ciencia de Datos" in context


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
