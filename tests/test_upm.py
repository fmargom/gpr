"""Tests del conector UPM (SCRUM-102) con un fixture JSON real de la API del HUB."""

from __future__ import annotations

from datetime import UTC, datetime

from connectors.upm import mapper, parser
from connectors.upm.extractor import UPMConnector
from tests.conftest import fixture

NOW = datetime(2026, 11, 21, tzinfo=UTC)


def _parsed() -> dict[str, dict]:
    return {p["id"]: p for p in parser.parse_terms_page(fixture("upm/donde_page.json"))}


def test_parse_group_with_lines_and_director():
    p = _parsed()["626"]
    assert p["name"] == "Abordajes Multidisciplinares en la Interfaz Planta-Microorganismo"
    assert p["acronym"] == "MAPMI"
    assert p["group_type"] == "group"
    assert len(p["lines"]) == 5
    assert p["lines"][1] == "Bioinformática"
    assert p["people"] == [{"full_name": "José Manuel Palacios Alberti", "role": "director"}]
    assert p["website"] is None and p["description"] is None


def test_parse_description_and_website():
    p = _parsed()["632"]
    assert p["website"] == "http://afipe.es/"
    assert p["description"].startswith("Nuestro grupo trabaja")
    assert "<" not in p["description"]


def test_group_types():
    p = _parsed()
    assert p["576"]["group_type"] == "centre"
    assert p["236"]["group_type"] == "institute"
    assert p["10701"]["people"] == [] and p["10701"]["lines"] == []


def test_placeholder_term_is_skipped():
    assert "42" not in _parsed()


def test_no_emails_anywhere():
    for p in _parsed().values():
        assert "@" not in repr(p)


def test_mapper():
    r = mapper.to_record(_parsed()["626"], source_url=parser.page_url(1), retrieved_at=NOW)
    assert r.university_code == "UPM"
    assert r.external_id == "626"
    assert str(r.official_url).startswith("https://www.upm.es/recursosidi/map/")
    assert [line.name for line in r.lines][0] == "Asociación de bacterias simbióticas con platas"
    assert r.researchers[0].role == "director"


class _FakeClient:
    def __init__(self) -> None:
        self.urls: list[str] = []

    def get_html(self, url: str) -> str:
        self.urls.append(url)
        return fixture("upm/donde_page.json")


def test_connector_runs_single_short_page():
    client = _FakeClient()
    records = list(UPMConnector(client).run())
    assert len(client.urls) == 1  # página con < PER_PAGE elementos: no se pide la siguiente
    assert {r.external_id for r in records} == {"236", "576", "626", "632", "10701"}
