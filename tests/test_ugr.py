"""Tests del conector UGR (Oferta I+D+i, ofertaimasd.ugr.es) con fixtures HTML guardados (SCRUM-101)."""

from __future__ import annotations

from datetime import UTC, datetime

from connectors.ugr import mapper, parser
from tests.conftest import FIXTURES, fixture

NOW = datetime(2026, 11, 21, tzinfo=UTC)


def test_sections_from_home():
    sections = parser.parse_sections(fixture("ugr/home.html"))
    assert len(sections) == 9
    assert len(parser.parse_sections(fixture("ugr/home.html"), areas_only=False)) > 30
    assert "https://ofertaimasd.ugr.es/tic/grupos-de-investigacion/" in sections
    assert "https://ofertaimasd.ugr.es/hum/grupos-de-investigacion/" in sections
    assert not any("/faq/" in s or "/advanced-search/" in s for s in sections)


def test_listing_page():
    groups, has_next = parser.parse_listing(fixture("ugr/listado_tic.html"))
    assert has_next
    assert len(groups) >= 10
    assert (
        groups["laboratorio-de-inteligencia-artificial-sostenible-sail"]
        == "https://ofertaimasd.ugr.es/tic/grupos-de-investigacion/laboratorio-de-inteligencia-artificial-sostenible-sail/"
    )


def test_split_title():
    assert parser.split_title("TIC-216: Grupo de Nanoelectrónica") == ("Grupo de Nanoelectrónica", "TIC-216")
    assert parser.split_title("TIC-24: Software libre") == ("Software libre", "TIC-024")
    assert parser.split_title("AGR-139 Fijación de nitrógeno") == ("Fijación de nitrógeno", "AGR-139")
    assert parser.split_title("Laboratorio SAIL") == ("Laboratorio SAIL", None)


def test_group_with_code_and_lines():
    p = parser.parse_group_page(fixture("ugr/grupo_tic216.html"))
    assert p["name"] == "Grupo de Investigación en Nanoelectrónica"
    assert p["code"] == "TIC-216"
    assert p["area"] == "Tecnologías de la Información y las Comunicaciones"
    assert len(p["lines"]) == 7
    assert p["lines"][2]["name"].startswith("Modelado compacto de dispositivos")
    assert p["lines"][2]["external_id"].startswith("modelado-compacto-de-dispositivos-para-simulacion")
    assert p["description"].startswith("El grupo de investigación TIC-216")
    assert "Sus líneas" not in p["description"]
    assert "Modelado compacto" not in p["description"]


def test_group_without_code_maps_to_record():
    url = (
        "https://ofertaimasd.ugr.es/tic/grupos-de-investigacion/laboratorio-de-inteligencia-artificial-sostenible-sail/"
    )
    p = parser.parse_group_page(fixture("ugr/grupo_sail.html"))
    rec = mapper.to_record("laboratorio-de-inteligencia-artificial-sostenible-sail", p, url=url, retrieved_at=NOW)
    assert rec.university_code == "UGR"
    assert rec.group_type == "group"
    assert rec.name == "Laboratorio de Inteligencia Artificial Sostenible (SAIL)"
    assert rec.acronym is None and rec.area is None
    assert rec.description.startswith("El Laboratorio de Inteligencia Artificial Sostenible")
    assert rec.lines == [] and rec.researchers == []
    assert "@" not in rec.model_dump_json()  # sin emails


def test_directors_from_open_data_csv():
    raw = (FIXTURES / "ugr/grupos_paidi.csv").read_bytes()
    directors = parser.parse_directors(parser.decode_csv(raw))
    assert directors["TIC-216"] == "Francisco J Gamiz Perez"
    assert directors["HUM-605"] == "Gloria Carballo García"
    assert directors["AGR-139"] == "Carmen Lluch Pla"
    assert len(directors) == 4


def test_group_record_with_director():
    url = "https://ofertaimasd.ugr.es/tic/grupos-de-investigacion/tic-216/"
    p = parser.parse_group_page(fixture("ugr/grupo_tic216.html"))
    rec = mapper.to_record("tic-216", p, url=url, retrieved_at=NOW, director="Francisco J Gamiz Perez")
    assert [(r.full_name, r.role) for r in rec.researchers] == [("Francisco J Gamiz Perez", "director")]
    assert mapper.to_record("tic-216", p, url=url, retrieved_at=NOW).researchers == []
