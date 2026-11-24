"""Tests del conector de la Universidad de Alicante (SCRUM-103) con fixtures HTML reales."""

from __future__ import annotations

from datetime import UTC, datetime

from connectors.ua import mapper, parser
from tests.conftest import fixture

NOW = datetime(2026, 11, 21, tzinfo=UTC)
URL_607 = "https://cvnet.cpd.ua.es/curriculum-breve/grp/es/grupo-de-optica-y-percepcion-visual-(gopv)/607"


def test_sector_links():
    links = parser.parse_sector_links(fixture("ua/actividad_index.html"))
    assert len(links) == 10
    assert all(u.startswith("https://innoua.ua.es/es/actividad-investigadora/") for u in links)


def test_group_links():
    groups = parser.parse_group_links(fixture("ua/actividad_tic.html"))
    assert len(groups) == 76
    assert groups["607"] == URL_607


def test_group_page():
    g = parser.parse_group_page(fixture("ua/grupo_607.html"))
    assert g["name"] == "Grupo de Óptica y Percepción Visual"
    assert g["acronym"] == "GOPV"
    assert g["area"] == "Ciencias Experimentales"
    assert g["website"] == "http://web.ua.es/es/gopv/"
    assert [line["name"] for line in g["lines"]] == ["Óptica visual", "Percepción visual"]
    assert g["description"].startswith("ÓPTICA VISUAL")


def test_group_page_without_acronym_nested_p():
    g = parser.parse_group_page(fixture("ua/grupo_431.html"))
    assert g["name"] == "grupoM. Redes y Middleware"
    assert g["acronym"] is None
    assert g["description"].startswith("* Soluciones para la gestión")
    assert len(g["lines"]) == 1


def test_people_roles_and_no_personal_ids():
    people = parser.parse_people(fixture("ua/investigadores_607.html"))
    assert len(people) == 17
    director = [p for p in people if p["role"] == "director"]
    assert [p["full_name"] for p in director] == ["DE FEZ SÁIZ, MARÍA DOLORES"]
    assert director[0]["external_id"] == "9070"
    assert sum(p["role"] == "collaborator" for p in people) == 4
    assert all("@" not in str(v) for p in people for v in p.values())


def test_mapper():
    parsed = parser.parse_group_page(fixture("ua/grupo_607.html"))
    people = parser.parse_people(fixture("ua/investigadores_607.html"))
    rec = mapper.to_record("607", parsed, people, url=URL_607, retrieved_at=NOW)
    assert rec.university_code == "UA"
    assert rec.group_type == "group"
    assert rec.external_id == "607"
    assert len(rec.lines) == 2
    assert len(rec.researchers) == 17


def test_services_become_capabilities():
    """SCRUM-128: "Servicios que ofrecen" -> una capacidad `service` por viñeta; sin encabezados en mayúsculas."""
    caps = parser.parse_group_page(fixture("ua/grupo_607.html"))["capabilities"]
    assert len(caps) == 5 and {c["kind"] for c in caps} == {"service"}
    assert caps[0]["name"].startswith("Desarrollo de modelos óptico-geométricos")
    assert not any(c["name"].isupper() or "PERCEPCIÓN VISUAL" in c["name"] for c in caps)
    assert all(len(c["name"]) <= 201 for c in caps)
    caps431 = parser.parse_group_page(fixture("ua/grupo_431.html"))["capabilities"]
    assert len(caps431) == 4 and caps431[0]["name"].startswith("Soluciones para la gestión")
    assert parser.split_services(None) == [] and parser.split_services("Sin datos") == []
