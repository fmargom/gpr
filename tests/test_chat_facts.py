"""SCRUM-145: catálogo dinámico de universidades, preguntas de datos y respuestas fuera de tema en el chat."""

from __future__ import annotations

import json

import pytest

from backend.app import chat as chat_mod
from backend.app.chat_facts import FactItem, Facts, detect, facts_text, validate_facts_reply
from connectors.models import known_universities
from tests.test_chat import FakeLLM, client_for


# --- catálogo ------------------------------------------------------------------------------------------------
def test_catalog_has_every_university_of_the_csv():
    assert set(chat_mod.UNIVERSITIES) == set(known_universities())
    assert len(chat_mod.UNIVERSITIES) >= 10
    enum = chat_mod.INTERPRET_SCHEMA["properties"]["universities"]["items"]["enum"]
    assert set(enum) == set(known_universities())
    for code in chat_mod.UNIVERSITIES:  # el prompt ya no habla solo de tres universidades
        assert code in chat_mod.INTERPRET_SYSTEM


@pytest.mark.parametrize(
    ("text", "code"),
    [
        ("grupos de la Universidad de Granada", "UGR"),
        ("algo en Alicante", "UA"),
        ("solo de la UPM", "UPM"),
        ("en la Universidad de La Rioja", "UNIRIOJA"),
        ("en Burgos", "UBU"),
        ("en la Universidad de León", "ULE"),
    ],
)
def test_aliases_cover_new_universities(text, code):
    assert chat_mod._mentions(code, text)


def test_catalog_universities_are_not_reported_as_unsupported():
    assert chat_mod.unsupported_universities("¿y en la UPM o la UGR?") == []
    assert chat_mod.unsupported_universities("solo de la UCM") == ["UCM"]


def test_exclusion_keeps_the_rest_of_the_catalog():
    assert chat_mod.effective_universities(None, ["UV"]) == [u for u in chat_mod.UNIVERSITIES if u != "UV"]


# --- detección -----------------------------------------------------------------------------------------------
@pytest.mark.parametrize(
    ("text", "kind", "args"),
    [
        ("¿Qué investigador ha publicado más en la UA?", "top_researchers", {}),
        ("¿Quién ha publicado más sobre robótica en la UPV?", "top_researchers", {"topic": "robotica"}),
        ("¿Cuántos grupos tiene la UC3M?", "university_stats", {}),
        ("Publicaciones del grupo GRIS", "group_publications", {"group": "gris"}),
        ("¿Quién es Ana García López?", "find_person", {"person": "ana garcia lopez"}),
        ("Me interesa la robótica", None, {}),
        ("Busca grupos de robótica", None, {}),
        ("¿Quién es el mejor grupo de robótica?", None, {}),
        ("Hola", None, {}),
    ],
)
def test_detect(text, kind, args):
    assert detect(text) == (kind, args)


# --- redacción sin inventar ----------------------------------------------------------------------------------
FACTS = Facts(
    kind="top_researchers",
    title="Investigadores de la UA con más publicaciones vinculadas",
    university="UA",
    items=[
        FactItem(label="Pérez, Juan", value=42, detail="UA", url="https://orcid.org/0000-0001"),
        FactItem(label="Gómez, Eva", value=30, detail="UA"),
    ],
)


def test_facts_text_lists_data_and_sources():
    text = facts_text(FACTS)
    assert "**Pérez, Juan** — 42 publicaciones" in text and "**Gómez, Eva** — 30" in text
    assert "https://orcid.org/0000-0001" in text
    empty = facts_text(Facts(kind="find_person", title="Investigadores que coinciden con «x»"))
    assert "no he encontrado" in empty


def test_validate_facts_reply_rejects_invented_numbers_and_names():
    ok = "**Pérez, Juan** lidera con 42 publicaciones, seguido de **Gómez, Eva** (30)."
    assert validate_facts_reply(ok, FACTS) == []
    assert validate_facts_reply("**Pérez, Juan** tiene 57 publicaciones.", FACTS)
    assert validate_facts_reply("**López, Ana** es la primera.", FACTS)
    assert validate_facts_reply("Ver https://example.org", FACTS)


# --- endpoint /chat ------------------------------------------------------------------------------------------
@pytest.fixture
def fake_facts(monkeypatch):
    calls = []

    def fetch(pool, kind, args, university):
        calls.append({"kind": kind, "args": args, "university": university})
        return FACTS

    monkeypatch.setattr("backend.app.chat.fetch_facts", fetch)
    monkeypatch.setattr("backend.app.chat.rank", lambda *a, **k: pytest.fail("no debe recomendar grupos"))
    return calls


def _ask(text, llm=None):
    with client_for(None, llm=llm) as c:
        r = c.post("/chat", json={"messages": [{"role": "user", "content": text}]})
    assert r.status_code == 200
    return r.json()


def test_chat_data_question_without_llm_uses_template(fake_facts):
    body = _ask("¿Qué investigador ha publicado más en la UA?")
    assert body["intent"] == "data" and body["status"] == "ok" and body["mode"] == "lexical"
    assert fake_facts[-1] == {"kind": "top_researchers", "args": {}, "university": "UA"}
    assert "**Pérez, Juan** — 42" in body["reply"]
    assert body["facts"]["items"][0]["value"] == 42 and body["recommendations"] == []


def test_chat_data_question_llm_only_writes_with_the_data(fake_facts):
    good = FakeLLM(reply="En la UA, **Pérez, Juan** encabeza la lista con 42 publicaciones.")
    body = _ask("¿Qué investigador ha publicado más en la UA?", good)
    assert body["reply"].startswith("En la UA, **Pérez, Juan**") and "Fuentes:" in body["reply"]
    # el LLM solo recibe los datos de la consulta
    assert json.loads(good.calls[-1]["messages"][-1]["content"])["DATOS"]["items"][0]["label"] == "Pérez, Juan"

    bad = FakeLLM(reply="**Pérez, Juan** tiene 99 publicaciones y 5 premios.")
    body = _ask("¿Qué investigador ha publicado más en la UA?", bad)
    assert "99" not in body["reply"] and "**Pérez, Juan** — 42" in body["reply"]


def test_chat_data_question_from_llm_interpretation_is_grounded(fake_facts):
    llm = FakeLLM(on_topic=True, data_question="find_person", data_person="Juan Pérez", data_group="Inventado")
    _ask("¿Me buscas a Juan Pérez?", llm)
    assert fake_facts[-1]["kind"] == "find_person"
    assert fake_facts[-1]["args"] == {"person": "Juan Pérez"}  # data_group no lo ha escrito el usuario


def test_chat_off_topic_greeting_keeps_natural_prompt(monkeypatch):
    monkeypatch.setattr("backend.app.chat.rank", lambda *a, **k: pytest.fail("no debe buscar"))
    llm = FakeLLM(on_topic=False, reply="¡Hola! Cuéntame qué tema te interesa.")
    body = _ask("hola, ¿cómo funciona esta web?", llm)
    assert body["status"] == "off_topic" and body["reply"].startswith("¡Hola!")
    assert "Explorar" in llm.calls[-1]["system"] and "saludo" in llm.calls[-1]["system"]


# --- SQL (BD de test con seed) -------------------------------------------------------------------------------
def test_fact_queries_on_seed(seeded_db):
    import psycopg
    from psycopg.rows import dict_row

    from backend.app.chat_facts import find_person, top_researchers, university_stats

    with psycopg.connect(seeded_db, row_factory=dict_row) as conn:
        person = find_person(conn, "Ana García", None)
        assert [i.label for i in person.items] == ["García López, Ana"]
        assert find_person(conn, "Nadie Inexistente", None).items == []
        stats = university_stats(conn, "UPV")
        assert stats.university == "UPV" and any(i.label == "Grupos activos" and i.value > 0 for i in stats.items)
        assert university_stats(conn, None).items
        top = top_researchers(conn, "UPV", None)  # el seed no vincula publicaciones: lista vacía, sin inventar
        assert all(i.value and i.value > 0 for i in top.items)
