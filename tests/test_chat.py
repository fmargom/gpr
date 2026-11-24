"""Endpoints /recommend y /chat (SCRUM-59), cliente Gemini (SCRUM-51) y search_concepts."""

from __future__ import annotations

import json

import httpx
import psycopg
import pytest
from fastapi.testclient import TestClient

from backend.app.chat import UNIVERSITIES
from backend.app.config import Settings
from backend.app.llm import GeminiClient, LLMError
from backend.app.main import create_app


class FakeLLM:
    """Sustituye a GeminiClient: devuelve una interpretación fija y registra las llamadas."""

    def __init__(
        self, concepts=None, universities=None, on_topic=True, fail=False, reply="Te recomiendo estos.",
        profile=None, wants_report=False, suggestions=None, language="es", narrative=None, **extra,
    ):  # fmt: skip
        self.interpretation = {
            "concepts": concepts or [],
            "universities": universities or [],
            "on_topic": on_topic,
            "profile": profile or {},
            "wants_report": wants_report,
            "language": language,
            "suggestions": suggestions or [],
            **extra,  # campos de seguimiento (SCRUM-54): cities, excluded_universities, asks_unavailable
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
    [{}, {"q": "a"}, {"q": "x" * 501}, {"q": "robótica", "university": ["UCM"]}, {"q": "robótica", "limit": 0}],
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
        "fuera_de_catalogo": [], "dato_no_disponible": False,
    }  # fmt: skip
    assert out["asked"]["report_ready"] is True  # petición expresa del informe


# --- SCRUM-54: follow-up y estado de la conversación (LLM simulado, sin red ni base de datos) -----------
def _fake_rec(n=1, university="UPV", city="Valencia"):
    from backend.app.ranking import Components, Evidence
    from backend.app.recommend import Recommendation

    return Recommendation(
        group_id=n, group_name=f"Grupo de Visión {n}", acronym=None, group_type="group", university_code=university,
        university_name=university, city=city, official_url=f"https://example.org/g/{n}", score=0.7, affinity="alta",
        components=Components(lexical=0.7), contributions={"lexical": 0.7}, explanation="x", tags=[],
        matched_fields=[], matched_lines=[], evidence=Evidence(source_url=f"https://example.org/g/{n}"),
    )  # fmt: skip


@pytest.fixture
def fake_rank(monkeypatch):
    """Sustituye al recomendador: registra los filtros con los que se llama y devuelve un grupo."""
    calls = []

    def rank(pool, embedder, **kwargs):
        calls.append(kwargs)
        return type("R", (), {"total": 1})()

    monkeypatch.setattr("backend.app.chat.rank", rank)
    monkeypatch.setattr("backend.app.chat.to_recommendations", lambda result: [_fake_rec()])
    return calls


VISION = [{"terms": ["visión por computador", "computer vision"]}]
HISTORY = [
    {"role": "user", "content": "Me interesa la visión por computador, sé Python"},
    {"role": "assistant", "content": "Te recomiendo el **Grupo de Visión 1** [1]."},
]


def _follow_up(text, fake_rank, **interp):
    llm = FakeLLM(**({"concepts": VISION, "profile": {"interest_area": "visión por computador"}} | interp))
    with client_for(None, llm=llm) as c:
        r = c.post("/chat", json={"messages": [*HISTORY, {"role": "user", "content": text}]})
    assert r.status_code == 200
    return r.json(), fake_rank[-1], llm


def test_follow_up_city_keeps_topic_and_filters_by_city(fake_rank):
    body, call, llm = _follow_up("¿y en Madrid?", fake_rank, cities=["Madrid"])
    assert call["cities"] == ["Madrid"] and call["concepts"] == [VISION[0]["terms"]]
    assert body["context"]["cities"] == ["Madrid"]
    assert body["context"]["topic"] == "visión por computador"
    # el LLM recibe el historial completo para combinar el refinamiento con la consulta previa
    assert [m["content"] for m in llm.calls[0]["messages"]][-1] == "¿y en Madrid?"
    assert len(llm.calls[0]["messages"]) == 3


def test_follow_up_restrict_and_exclude_universities(fake_rank):
    body, call, _ = _follow_up("solo de la UPV", fake_rank, universities=["UPV"])
    assert call["universities"] == ["UPV"] and body["context"]["universities"] == ["UPV"]
    body, call, _ = _follow_up("quita la UV", fake_rank, excluded_universities=["UV"])
    assert call["universities"] == [u for u in UNIVERSITIES if u != "UV"]
    assert body["context"]["excluded_universities"] == ["UV"]


def test_follow_up_ignores_filters_the_user_did_not_say(fake_rank):
    body, call, _ = _follow_up("más centrado en visión artificial", fake_rank, universities=["UC3M"], cities=["Madrid"])
    assert call["universities"] is None and call["cities"] is None
    assert body["context"]["universities"] == [] and body["context"]["cities"] == []


def test_follow_up_university_outside_catalog_is_not_invented(fake_rank):
    body, call, llm = _follow_up("solo de la UCM", fake_rank, reply="La UCM no está en el catálogo.")
    assert body["context"]["unsupported_universities"] == ["UCM"]
    assert call["concepts"] == [VISION[0]["terms"]]  # se mantiene la búsqueda anterior
    assert json.loads(llm.calls[1]["messages"][-1]["content"])["ESTADO"]["fuera_de_catalogo"] == ["UCM"]


def test_follow_up_unavailable_data_is_flagged(fake_rank):
    body, _, llm = _follow_up("¿cuál tiene más investigadores?", fake_rank, asks_unavailable=True)
    assert body["context"]["unavailable_data"] is True
    assert json.loads(llm.calls[1]["messages"][-1]["content"])["ESTADO"]["dato_no_disponible"] is True
    # sin LLM la plantilla tampoco inventa el dato
    with client_for(None, llm=FakeLLM(fail=True)) as c:
        msgs = [*HISTORY, {"role": "user", "content": "solo de la UCM"}]
        body = c.post("/chat", json={"messages": msgs}).json()
    assert body["mode"] == "lexical" and "UCM no está en el catálogo" in body["reply"]
    assert "visión por computador" in fake_rank[-1]["query"]  # refinamiento corto: se apoya en el tema anterior


def test_trim_history_keeps_first_user_message_and_recent_ones():
    from backend.app.chat import trim_history

    msgs = [{"role": "user", "content": "tema inicial"}]
    for i in range(9):
        msgs += [{"role": "assistant", "content": "a" * 1500}, {"role": "user", "content": f"refinamiento {i}"}]
    out = trim_history(msgs, max_chars=5000)
    assert out[0]["content"] == "tema inicial" and out[-1]["content"] == "refinamiento 8"
    assert sum(len(m["content"]) for m in out) <= 5000 and len(out) < len(msgs)


# --- SCRUM-122: comparar y sugerir oportunidades (sin red ni base de datos) ---------------------------------
def _cmp_item(i, name, uni="UPV", pubs=10):
    from backend.app.compare import CompareItem, GroupKpis

    return CompareItem(
        id=str(i), name=name, university_code=uni, city="Valencia",
        kpis=GroupKpis(lines=3, researchers=8, publications=pubs, projects=2),
    )  # fmt: skip


def _opp(i, deadline="2099-01-31", score=0.8):
    from backend.app.opportunities import Opportunity

    return Opportunity(
        id=i, type="phd", title=f"Contrato predoctoral {i}", organization="AEI", deadline=deadline, status="open",
        url=f"https://example.org/o/{i}", source="aei", group_ids=[1], score=score,
    )  # fmt: skip


@pytest.fixture
def fake_data(monkeypatch, fake_rank):
    """Sustituye la resolución de grupos, /compare y /opportunities; registra con qué se llaman."""
    calls = {"compare": [], "opps": [], "resolve": []}

    def resolve(pool, names, text):
        calls["resolve"].append(names)
        return [i for i, n in enumerate(["Grupo de Visión 1", "Grupo de Visión 2"], 1) if n in names]

    def compare(pool, kind, ids):
        from backend.app.compare import CompareResponse
        from backend.app.universities import Kpis

        calls["compare"].append((kind, ids))
        if kind == "university":
            kpis = Kpis(groups=5, lines=1, researchers=1, publications=1, projects=1)
            return CompareResponse(
                kind=kind, items=[_cmp_item(c, c, uni=c).model_copy(update={"kpis": kpis}) for c in ids]
            )
        return CompareResponse(kind=kind, items=[_cmp_item(i, f"Grupo de Visión {i}", pubs=10 * i) for i in ids])

    def opps(request, group_ids, profile_text, types, goal_text=None):
        calls["opps"].append((group_ids, profile_text, types))
        return [_opp(1)], "Oportunidades abiertas relacionadas por afinidad. La afinidad es orientativa."

    monkeypatch.setattr("backend.app.chat.resolve_group_ids", resolve)
    monkeypatch.setattr("backend.app.chat.fetch_comparison", compare)
    monkeypatch.setattr("backend.app.chat.find_opportunities", opps)
    return calls


PREVIOUS = {"role": "assistant", "content": "Te recomiendo **Grupo de Visión 1** [1] y **Grupo de Visión 2** [2]."}


def _chat(llm, *msgs):
    with client_for(None, llm=llm) as c:
        r = c.post("/chat", json={"messages": list(msgs)})
    assert r.status_code == 200, r.text
    return r.json()


def test_detects_compare_and_opportunity_intents():
    from backend.app.chat import opportunity_request, referenced_groups, residual_topic, wants_comparison

    assert wants_comparison("Compara el PRHLT con el VRAIN")
    assert wants_comparison("UPV vs UC3M en robótica")
    assert wants_comparison("¿Cuál es mejor para IA, el grupo A o el B?")
    assert not wants_comparison("grupos de visión por computador")
    assert opportunity_request("¿hay becas de doctorado?") == ("scholarship", "grant", "phd")
    assert opportunity_request("busco un TFG") == ("tfg", "internship", "scholarship")
    assert opportunity_request("visión por computador") is None
    cited = {1: "Grupo A", 2: "Grupo B", 3: "Grupo C"}
    assert referenced_groups("compara el primero y el tercero", cited) == ["Grupo A", "Grupo C"]
    assert referenced_groups("¿cuál es mejor, [2] o [3]?", cited) == ["Grupo B", "Grupo C"]
    assert referenced_groups("compara grupo b con grupo a", cited) == ["Grupo A", "Grupo B"]
    assert referenced_groups("compara estos", cited) == ["Grupo A", "Grupo B", "Grupo C"]
    assert residual_topic("UPV vs UC3M en robótica") == "robotica"
    assert residual_topic("Compara la UPV y la UV") is None


def test_chat_compares_previous_results_without_llm(fake_data):
    body = _chat(None, HISTORY[0], PREVIOUS, {"role": "user", "content": "compara el primero y el segundo"})
    assert body["intent"] == "compare" and body["status"] == "ok" and body["mode"] == "lexical"
    assert fake_data["compare"] == [("group", [1, 2])]
    cmp = body["comparison"]
    assert cmp["kind"] == "group" and [it["id"] for it in cmp["items"]] == ["1", "2"]
    # tabla con los datos reales y conclusión honesta que no juzga calidad
    assert "| Publicaciones | 10 | 20 |" in body["reply"]
    assert "**Grupo de Visión 2** tiene más publicaciones (20 frente a 10)" in cmp["conclusion"]
    assert "no calidad" in cmp["conclusion"]
    assert body["opportunities"][0]["url"] == "https://example.org/o/1"


def test_chat_compare_llm_conclusion_is_discarded_if_it_invents(fake_data):
    llm = FakeLLM(reply="**Grupo de Visión 2** es el mejor: tiene 99 publicaciones y está en el top 3 mundial.")
    body = _chat(llm, HISTORY[0], PREVIOUS, {"role": "user", "content": "¿cuál es mejor, [1] o [2]?"})
    assert "99 publicaciones" not in body["reply"] and "tiene más publicaciones (20 frente a 10)" in body["reply"]
    ok = FakeLLM(reply="**Grupo de Visión 2** publica más (20 frente a 10), aunque eso mide volumen, no calidad.")
    body = _chat(ok, HISTORY[0], PREVIOUS, {"role": "user", "content": "¿cuál es mejor, [1] o [2]?"})
    assert body["mode"] == "llm" and body["comparison"]["conclusion"].startswith("**Grupo de Visión 2** publica")


def test_chat_compares_universities_by_topic(fake_data, monkeypatch):
    recs = [_fake_rec(7, "UPV"), _fake_rec(8, "UC3M", "Madrid")]
    monkeypatch.setattr("backend.app.chat.to_recommendations", lambda result: recs)
    body = _chat(None, {"role": "user", "content": "UPV vs UC3M en robótica"})
    assert fake_data["compare"][-1] == ("group", [7, 8])
    assert body["comparison"]["topic"] == "robotica"
    assert body["comparison"]["topic_affinity"] == {"7": "alta", "8": "alta"}
    assert [s["group_id"] for s in body["sources"]] == [7, 8]
    assert "más afín a **Grupo de Visión 7**" in body["comparison"]["conclusion"]


def test_chat_compares_universities_globally(fake_data):
    _chat(None, {"role": "user", "content": "Compara la UPV y la UV"})
    assert fake_data["compare"][-1] == ("university", ["UPV", "UV"])


def test_chat_compare_unresolved_asks_instead_of_inventing(fake_data):
    body = _chat(None, {"role": "user", "content": "compara el grupo Foo con el Bar"})
    assert body["intent"] == "compare" and body["status"] == "no_results" and body["comparison"] is None
    assert "al menos dos grupos" in body["reply"] and fake_data["compare"] == []


def test_chat_suggests_opportunities_after_recommending(fake_data):
    body = _chat(None, USER)
    assert body["intent"] == "recommend" and fake_data["opps"][-1][0] == [1]
    assert body["opportunities"][0]["deadline"] == "2099-01-31"
    assert "[Contrato predoctoral 1](https://example.org/o/1)" in body["reply"] and "31/01/2099" in body["reply"]
    assert body["opportunities_note"] and "orientativa" in body["reply"]
    # pregunta directa sin tema (el LLM la marca fuera de tema): solo oportunidades, por perfil y tipo
    body = _chat(FakeLLM(on_topic=False), {"role": "user", "content": "¿hay becas de doctorado?"})
    assert body["intent"] == "opportunities" and body["status"] == "ok" and body["recommendations"] == []
    assert fake_data["opps"][-1][0] == [] and fake_data["opps"][-1][2] == ("scholarship", "grant", "phd")


def test_find_opportunities_never_requests_expired(monkeypatch):
    from backend.app.chat import find_opportunities
    from backend.app.opportunities import OpportunitiesResponse

    seen = []

    def fake_list(request, **kw):
        seen.append(kw)
        return OpportunitiesResponse(total=1, limit=5, offset=0, items=[_opp(kw.get("group_id") or 9)])

    monkeypatch.setattr("backend.app.chat.list_opportunities", fake_list)
    items, note = find_opportunities(None, [1, 2], "visión artificial doctorado", ("phd",))
    assert all(kw["include_expired"] is False and kw["status"] is None for kw in seen)
    assert [kw.get("group_id") for kw in seen][:2] == [1, 2] and seen[-1]["profile"]
    assert {o.id for o in items} == {1, 2, 9} and "orientativa" in note


def test_long_assistant_message_in_history_is_truncated_not_rejected():
    from backend.app.chat import MAX_ASSISTANT_CHARS, ChatRequest

    req = ChatRequest(
        messages=[
            {"role": "user", "content": "hola"},
            {"role": "assistant", "content": "x" * 5000},
            {"role": "user", "content": "sigue"},
        ]
    )
    assert len(req.messages[1].content) == 5000 <= MAX_ASSISTANT_CHARS
    with pytest.raises(ValueError):
        ChatRequest(messages=[{"role": "user", "content": "x" * 2001}])


def test_opportunity_level_matches_goal():
    from backend.app.chat import level_fits, target_level

    assert target_level("quiero hacer un doctorado en IA") == "doctorado"
    assert target_level("busco postdoc") == "postdoc"
    assert target_level("aeronáutica") is None
    assert not level_fits("grado", "doctorado")
    assert level_fits("Máster", "doctorado") and level_fits(None, "doctorado")
