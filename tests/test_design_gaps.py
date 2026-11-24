"""SCRUM-129: huecos del diseño original — LLMProvider (Gemini/Ollama), taxonomía TFG/TFM/hosting_offer,
palabras clave, unidades organizativas, financiador de proyectos y feedback humano (REC-10)."""

from __future__ import annotations

import json

import httpx
import psycopg
import pytest

from backend.app.config import Settings
from backend.app.feedback import RateLimiter
from backend.app.llm import GeminiProvider, LLMError, OllamaProvider, make_provider, provider_name
from pipeline.keywords import extract_keywords, tokens
from pipeline.load import UNITS_SQL
from pipeline.opportunities.model import classify, is_relevant
from tests.test_api import client_for
from tests.test_chat import client_for as chat_client

USER = {"role": "user", "content": "hola"}


# --- LLMProvider ---------------------------------------------------------------------------------
def _settings(**kw) -> Settings:
    return Settings(_env_file=None, **kw)


def test_provider_selection():
    assert provider_name(_settings()) == "none"
    assert provider_name(_settings(gemini_api_key="k")) == "gemini"
    assert provider_name(_settings(gemini_api_key="k", llm_provider="none")) == "none"
    assert provider_name(_settings(llm_provider="ollama")) == "ollama"
    assert make_provider(_settings()) is None
    assert make_provider(_settings(llm_provider="gemini")) is None  # sin clave: modo plantillas, sin excepción
    assert isinstance(make_provider(_settings(gemini_api_key="k")), GeminiProvider)
    assert isinstance(make_provider(_settings(llm_provider="ollama")), OllamaProvider)


def _ollama(handler, **kw) -> OllamaProvider:
    s = _settings(llm_provider="ollama", ollama_url="http://ollama:11434/", ollama_model="tiny", **kw)
    return OllamaProvider(s, transport=httpx.MockTransport(handler))


def test_ollama_sends_chat_and_parses_json(monkeypatch):
    seen = {}

    def handler(req: httpx.Request):
        seen["url"], seen["body"] = str(req.url), json.loads(req.content)
        return httpx.Response(200, json={"message": {"role": "assistant", "content": '{"ok": true}'}})

    out = _ollama(handler).generate("sys", [USER, {"role": "assistant", "content": "a"}], schema={"type": "object"})
    assert out == {"ok": True}
    assert seen["url"] == "http://ollama:11434/api/chat"
    b = seen["body"]
    assert b["model"] == "tiny" and b["stream"] is False and b["format"] == {"type": "object"}
    assert [m["role"] for m in b["messages"]] == ["system", "user", "assistant"]


def test_ollama_retries_and_raises_llm_error(monkeypatch):
    monkeypatch.setattr("backend.app.llm.time.sleep", lambda s: None)
    calls = []

    def handler(req):
        calls.append(1)
        return httpx.Response(503)

    with pytest.raises(LLMError, match="HTTP 503"):
        _ollama(handler).generate("sys", [USER])
    assert len(calls) == 2  # mismos reintentos que Gemini

    def down(req):
        raise httpx.ConnectError("no hay ollama")

    with pytest.raises(LLMError, match="ConnectError"):
        _ollama(down).generate("sys", [USER])

    with pytest.raises(LLMError, match="JSON"):
        _ollama(lambda r: httpx.Response(200, json={"message": {"content": "no json"}})).generate(
            "sys", [USER], schema={"type": "object"}
        )


def test_chat_degrades_to_templates_when_ollama_down():
    """Cualquier LLMProvider se puede inyectar en la app (mismo contrato que Gemini)."""

    class Down(OllamaProvider):
        def __init__(self):
            self.models = ["x"]
            self._http = httpx.Client(transport=httpx.MockTransport(lambda r: httpx.Response(500)))

    with chat_client(None, llm=Down()) as c:
        assert c.get("/health").json()["llm"] == "configured"


# --- Taxonomía de oportunidades ------------------------------------------------------------------
@pytest.mark.parametrize(
    "title,expected",
    [
        ("Becas para la realización de Trabajos de Final de Grado (TFG)", ("tfg", "grado")),
        ("Ayudas para Trabajo Fin de Máster en empresas", ("tfm", "master")),
        ("Convocatoria de grupos de acogida para investigadores MSCA", ("hosting_offer", None)),
        ("Ayudas para contratos predoctorales FPI", ("phd", "doctorado")),
    ],
)
def test_classify_new_types(title, expected):
    assert classify(title) == expected


def test_hosting_offer_is_relevant():
    assert is_relevant("Oferta de acogida de investigadores postdoctorales")


def test_opportunities_accept_new_type_filter():
    with client_for(None) as c:
        assert c.get("/opportunities", params={"type": "tfm"}).status_code == 503  # válido, falta BD
        assert c.get("/opportunities", params={"type": "nope"}).status_code == 422


# --- Palabras clave ------------------------------------------------------------------------------
def test_keywords_tfidf_without_stopwords():
    assert tokens("El análisis de las redes neuronales and the data") == ["redes", "neuronales", "data"]
    kws = extract_keywords(
        [
            ("Redes neuronales profundas", "Aprendizaje profundo con redes neuronales para visión por computador"),
            ("Hidrología de cuencas", "Modelos de cuencas y recursos hídricos para la gestión del agua"),
            ("Redes de sensores", "Sensores inalámbricos para la monitorización del agua"),
        ]
    )
    assert all(len(k) <= 8 for k in kws)
    assert "neuronales" in kws[0][:3] and "cuencas" in kws[1][:2]
    assert not {"para", "con", "the", "del"} & {w for k in kws for w in k}


# --- Feedback -------------------------------------------------------------------------------------
def test_rate_limiter_window():
    rl = RateLimiter(limit=2, window_s=10)
    assert rl.allow("a", 0) and rl.allow("a", 1) and not rl.allow("a", 2)
    assert rl.allow("b", 2)  # por clave
    assert rl.allow("a", 12)  # la ventana se desliza


@pytest.mark.parametrize(
    "body",
    [
        {"query": "agua", "group_id": 1, "rating": 0},
        {"query": "", "group_id": 1, "rating": 1},
        {"query": "agua", "group_id": 0, "rating": 1},
        {"query": "agua", "group_id": 1, "rating": 1, "session_hash": "con espacios"},
        {"query": "agua", "group_id": 1, "rating": 1, "comment": "x" * 501},
    ],
)
def test_feedback_validation(body):
    with client_for(None) as c:
        assert c.post("/feedback", json=body).status_code == 422


# --- Con base de datos ---------------------------------------------------------------------------
@pytest.fixture(scope="module")
def gaps_db(seeded_db):
    with psycopg.connect(seeded_db, autocommit=True) as conn:
        uni = conn.execute(
            "INSERT INTO university (code, name, city, source_url) VALUES ('GAPU', 'Univ. Huecos', 'Soria', 'x') "
            "RETURNING id"
        ).fetchone()[0]
        # Simula la carga de pipeline.load: staging + UNITS_SQL
        conn.execute(
            "CREATE TEMP TABLE stg_groups (university_code text, external_id text, name text, group_type text, "
            "parent_unit text, official_url text, source_url text, retrieved_at timestamptz)"
        )
        rows = [
            ("g1", "Grupo Uno", "group", "  Departamento de   Física "),
            ("g2", "Grupo Dos", "group", "Departamento de Física"),
            ("g3", "Grupo Tres", "group", "Facultad de Ciencias"),
            ("i1", "Instituto de Agua", "institute", None),
        ]
        for ext, name, gtype, parent in rows:
            conn.execute(
                "INSERT INTO research_group (university_id, external_id, name, group_type, parent_unit, official_url, "
                "source_url) VALUES (%s, %s, %s, %s, %s, 'https://o', 'https://s')",
                (uni, ext, name, gtype, parent),
            )
            conn.execute(
                "INSERT INTO stg_groups VALUES ('GAPU', %s, %s, %s, %s, 'https://o', 'https://s', now())",
                (ext, name, gtype, parent),
            )
        conn.execute(UNITS_SQL)
        conn.execute(UNITS_SQL)  # idempotente
        g1 = conn.execute("SELECT id FROM research_group WHERE external_id = 'g1' AND university_id = %s", (uni,))
        gid = g1.fetchone()[0]
        conn.execute(
            "INSERT INTO research_line (group_id, name, source_url, keywords) "
            "VALUES (%s, 'Óptica cuántica', 'x', '{optica,cuantica}')",
            (gid,),
        )
        conn.execute(
            "INSERT INTO project (source, external_id, title, programme, funder, source_url) "
            "VALUES ('cordis', 'GAP-1', 'Proyecto', 'HORIZON', 'European Commission (HORIZON)', 'x')"
        )
        pid = conn.execute("SELECT id FROM project WHERE external_id = 'GAP-1'").fetchone()[0]
        conn.execute("INSERT INTO group_project (group_id, project_id, source_url) VALUES (%s, %s, 'x')", (gid, pid))
    yield {"db": seeded_db, "uni": uni, "gid": gid}
    with psycopg.connect(seeded_db, autocommit=True) as conn:
        conn.execute("DELETE FROM project WHERE external_id = 'GAP-1'")
        conn.execute("DELETE FROM university WHERE id = %s", (uni,))


def test_units_built_from_parent_unit(gaps_db):
    with psycopg.connect(gaps_db["db"]) as conn:
        units = conn.execute(
            "SELECT name, type FROM organizational_unit WHERE university_id = %s ORDER BY name", (gaps_db["uni"],)
        ).fetchall()
        linked = conn.execute(
            "SELECT g.external_id, ou.name FROM research_group g JOIN organizational_unit ou ON ou.id = g.unit_id "
            "WHERE g.university_id = %s ORDER BY 1",
            (gaps_db["uni"],),
        ).fetchall()
    assert units == [
        ("Departamento de Física", "department"),
        ("Facultad de Ciencias", "faculty"),
        ("Instituto de Agua", "institute"),
    ]
    assert linked == [
        ("g1", "Departamento de Física"),
        ("g2", "Departamento de Física"),
        ("g3", "Facultad de Ciencias"),
    ]


def test_group_detail_exposes_unit_keywords_funder(gaps_db):
    with client_for(gaps_db["db"]) as c:
        d = c.get(f"/groups/{gaps_db['gid']}").json()
        assert d["unit"]["name"] == "Departamento de Física" and d["unit"]["type"] == "department"
        assert d["lines"][0]["keywords"] == ["optica", "cuantica"]
        assert d["projects"][0]["funder"] == "European Commission (HORIZON)"
        lst = c.get("/groups", params={"unit_id": d["unit"]["id"]}).json()
        assert sorted(i["name"] for i in lst["items"]) == ["Grupo Dos", "Grupo Uno"]
        lines = c.get("/research-lines", params={"group_id": gaps_db["gid"]}).json()
        assert lines["items"][0]["keywords"] == ["optica", "cuantica"]


def test_feedback_is_stored_without_public_read(gaps_db):
    with client_for(gaps_db["db"]) as c:
        ok = c.post("/feedback", json={"query": "  óptica  cuántica ", "group_id": gaps_db["gid"], "rating": 1})
        assert ok.status_code == 201 and ok.json() == {"ok": True}
        assert c.post("/feedback", json={"query": "x", "group_id": 999_999_999, "rating": -1}).status_code == 404
    with psycopg.connect(gaps_db["db"], autocommit=True) as conn:
        row = conn.execute(
            "SELECT query, rating, weights_version FROM recommendation_feedback WHERE group_id = %s",
            (gaps_db["gid"],),
        ).fetchone()
        assert row[0] == "óptica cuántica" and row[1] == 1 and row[2].startswith("w-")
        conn.execute("SET ROLE anon")
        with pytest.raises(psycopg.errors.InsufficientPrivilege):
            conn.execute("SELECT 1 FROM recommendation_feedback")
        conn.execute("RESET ROLE")
        from evaluation.feedback_report import summarize

        rep = summarize(conn)
        assert any(r["group_id"] == gaps_db["gid"] and r["up"] == 1 for r in rep["by_group"])
        conn.execute("DELETE FROM recommendation_feedback WHERE group_id = %s", (gaps_db["gid"],))
