"""Tests de los parsers con fixtures HTML guardados (SCRUM-31, 32, 34)."""

from __future__ import annotations

from datetime import UTC, datetime

from connectors.uc3m import mapper as uc3m_mapper
from connectors.uc3m import parser as uc3m
from connectors.upv import mapper as upv_mapper
from connectors.upv import parser as upv
from connectors.uv import mapper as uv_mapper
from connectors.uv import parser as uv
from tests.conftest import fixture

NOW = datetime(2026, 11, 7, tzinfo=UTC)


# --- UPV --------------------------------------------------------------------------------------
def test_upv_discovers_structure_codes():
    codes = upv.parse_structure_codes(fixture("upv/listado_lineas.html"))
    assert len(codes) == 67
    assert codes[0] == {
        "code": "IIAMA",
        "name": "Instituto Universitario de Ingeniería del Agua y del Medio Ambiente",
        "n_lines": 77,
    }
    assert len({c["code"] for c in codes}) == 67


def test_upv_lines_page():
    p = upv.parse_lines_page(fixture("upv/lineas_IIAMA.html"))
    assert p["name"] == "Instituto Universitario de Ingeniería del Agua y del Medio Ambiente"
    assert p["website"] == "http://www.iiama.upv.es"
    assert p["n_researchers"] == 54
    assert len(p["lines"]) == 77
    first = p["lines"][0]
    assert first["category"] == "CALIDAD DE AGUAS"
    assert first["name"] == "Calidad de aguas en ecosistemas acuáticos continentales"
    assert first["description"].startswith("Estudio de la calidad físico-química")


def test_upv_mapper_structure_as_group():
    p = upv.parse_lines_page(fixture("upv/lineas_IIAMA.html"))
    rec = upv_mapper.to_record("IIAMA", p, url="https://aplicat.upv.es/x", retrieved_at=NOW)
    assert rec.group_type == "institute"
    assert rec.description is None and rec.researchers == []
    assert rec.lines[0].category == "Calidad de aguas"
    assert len(rec.lines) == len({line.name.casefold() for line in rec.lines})  # sin duplicados


def test_upv_group_type_from_name():
    assert upv_mapper.group_type_from_name("Departamento De Dibujo") == "department"
    assert upv_mapper.group_type_from_name("Centro de Investigación en Gestión") == "centre"
    assert upv_mapper.group_type_from_name("Institut Universitari Valencià d'IA") == "institute"


# --- UV ---------------------------------------------------------------------------------------
def test_uv_discovery_links():
    assert len(uv.parse_subarea_links(fixture("uv/indice_grupos.html"))) == 6
    links = uv.parse_group_links(fixture("uv/subarea_tecnologies_fabricacio.html"))
    assert len(links) == 36
    assert "1286263401233" in links


def test_uv_group_page():
    p = uv.parse_group_page(fixture("uv/grupo_1286263401233.html"))
    assert (p["name"], p["acronym"]) == ("Grup Interacció humà-robot", "HRI")
    assert p["area"] == "Món digital, indústria i espai"
    assert p["description"].startswith("El grup HRI centra")
    assert [line["external_id"] for line in p["lines"]] == ["1286263429218", "1286263445149"]
    assert [(x["full_name"], x["role"], x["external_id"]) for x in p["people"]] == [
        ("GIRBES JUAN, VICENT", "director", "girjuan"),
        ("PEREZ SOLER, JOAQUIN", "collaborator", "jopeso3"),
    ]
    # "Persones de contacte" no es pertenencia al grupo
    assert p["ignored_people_sections"] == ["persones de contacte"]


def test_uv_never_keeps_emails():
    rec = uv_mapper.to_record(
        "1", uv.parse_group_page(fixture("uv/grupo_1286263401233.html")), url="https://www.uv.es/x", retrieved_at=NOW
    )
    assert "@" not in rec.model_dump_json()


# --- UC3M -------------------------------------------------------------------------------------
def test_uc3m_discovery_links():
    assert len(uc3m.parse_area_links(fixture("uc3m/home.html"))) == 6
    links = uc3m.parse_group_links(fixture("uc3m/area_engineering.html"))
    assert len(links) > 40
    assert all(u.startswith("https://www.uc3m.es/ss/Satellite/GruposInvestigacion/en/Detalle/") for u in links.values())


def test_uc3m_group_page_and_director_matching():
    p = uc3m.parse_group_page(fixture("uc3m/grupo_polymer_composites.html"))
    assert p["name"] == "Polymer Composites and Interphases"
    assert p["area"] == "Engineering"
    assert p["vivo_id"] == "grp2281"
    assert len(p["lines"]) == 6
    directors = [x for x in p["people"] if x["role"] == "director"]
    # "Francisco Javier González Benito" (cabecera) == "González Benito, Francisco Javier" (miembros)
    assert directors == [{"full_name": "González Benito, Francisco Javier", "role": "director"}]
    assert len(p["people"]) == 11
    rec = uc3m_mapper.to_record("1418666185270", p, url="https://www.uc3m.es/x", retrieved_at=NOW)
    assert rec.external_id == "grp2281"
