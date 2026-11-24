"""Tests del conector Dialnet CRIS (SCRUM-100) con fixtures HTML reales (La Rioja y Alcalá)."""

from __future__ import annotations

from datetime import UTC, datetime

from connectors.base import registry
from connectors.dialnet_cris import extractor, mapper, parser
from connectors.http import PoliteClient
from tests.conftest import fixture

NOW = datetime(2026, 11, 21, tzinfo=UTC)
UR = "https://investigacion.unirioja.es"
UAH = "https://portalcientifico.uah.es"


def test_group_list():
    groups = parser.parse_group_list(fixture("dialnet_cris/unirioja_listado.html"))
    assert len(groups) == 75
    assert groups["14"] == {"acronym": "PRIENOL", "name": "Grupo de Procesos Iterativos y Ecuaciones no Lineales"}


def test_group_detail_unirioja():
    g = parser.parse_group_detail(fixture("dialnet_cris/unirioja_grupo_14.html"), UR)
    assert g["name"] == "Grupo de Procesos Iterativos y Ecuaciones no Lineales"
    assert g["acronym"] == "PRIENOL"
    assert g["area"] == "Matemáticas"
    assert g["parent_unit"] == "Matemáticas y Computación"
    assert g["website"] is None  # la "web" es la propia ficha del portal
    people = g["researchers"]
    assert [p["role"] for p in people].count("director") == 1
    assert people[0] == {
        "full_name": "Miguel Angel Hernández Verón",
        "role": "director",
        "external_id": "93",
        "position": None,
        "profile_url": f"{UR}/investigadores/93/detalle",
    }
    assert sum(p["role"] == "collaborator" for p in people) == 2


def test_group_detail_uah_collaborators_and_no_history():
    g = parser.parse_group_detail(fixture("dialnet_cris/uah_grupo_9736.html"), UAH)
    assert g["acronym"] == "ACMA"
    assert g["area"] == "Ciencias Experimentales"
    roles = [p["role"] for p in g["researchers"]]
    # 18 = "Relación histórica de miembros" (18), sin duplicar personas
    assert len(roles) == 18
    assert roles.count("director") == 2
    assert roles.count("collaborator") == 9


def test_lines_tab_presence():
    assert parser.parse_group_detail(fixture("dialnet_cris/unirioja_grupo_14.html"), UR)["has_lines"]
    ubu = parser.parse_group_detail(fixture("dialnet_cris/ubu_grupo_1763.html"), "https://investigacion.ubu.es")
    assert not ubu["has_lines"]  # sin pestaña: /lineas daría 404
    assert ubu["researchers"]


def test_lines():
    lines = parser.parse_lines(fixture("dialnet_cris/unirioja_lineas_14.html"))
    assert len(lines) == 7
    assert lines[0] == "Resolución de ecuaciones no lineales en espacios de Banach mediante procesos iterativos"
    assert len(parser.parse_lines(fixture("dialnet_cris/uah_lineas_9736.html"))) == 9


def test_mapper():
    listed = parser.parse_group_list(fixture("dialnet_cris/unirioja_listado.html"))["14"]
    detail = parser.parse_group_detail(fixture("dialnet_cris/unirioja_grupo_14.html"), UR)
    lines = parser.parse_lines(fixture("dialnet_cris/unirioja_lineas_14.html"))
    url = f"{UR}/grupos/14/detalle"
    rec = mapper.to_record("UNIRIOJA", "14", listed, detail, lines, url=url, retrieved_at=NOW)
    assert rec.university_code == "UNIRIOJA"
    assert rec.group_type == "group"
    assert str(rec.official_url) == str(rec.source_url) == url
    assert len(rec.lines) == 7
    assert len(rec.researchers) == 6


def test_registered_universities_and_polite_interval():
    reg = registry()
    for code in ("UNIRIOJA", "UAH", "ULE", "UBU"):
        assert issubclass(reg[code], extractor.DialnetCRISConnector)
    with PoliteClient(min_interval=1.0) as client:
        extractor.UAHConnector(client)
        assert client.host_intervals["portalcientifico.uah.es"] >= extractor.MIN_INTERVAL
