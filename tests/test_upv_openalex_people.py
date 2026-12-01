"""SCRUM-149: personas UPV desde OpenAlex, solo para estructuras con institución propia en ROR/OpenAlex."""

from __future__ import annotations

import json
from datetime import UTC, datetime

from connectors.upv import mapper as upv_mapper
from connectors.upv import openalex_people as oap
from connectors.upv import parser as upv
from connectors.upv.extractor import UPVConnector
from tests.conftest import fixture

NOW = datetime(2026, 11, 24, tzinfo=UTC)


def test_parse_authors_fixture():
    people, cursor = oap.parse_authors(fixture("upv/openalex_authors_CBM.json"))
    assert cursor is None
    assert len(people) == 3
    p = people[0]
    assert p["external_id"] == "openalex:A5083680222"
    assert p["profile_url"] == "https://orcid.org/0000-0001-9099-0885"
    assert p["full_name"] in p["aliases"]


def test_parse_authors_drops_residual_profiles():
    payload = {"results": [{"id": "https://openalex.org/A1", "display_name": "X Y", "works_count": 1}]}
    assert oap.parse_authors(payload) == ([], None)


def test_only_units_with_own_ror_are_mapped():
    # Asignación fiable solo para estructuras que existen como institución OpenAlex; departamentos, no.
    assert set(oap.UNIT_INSTITUTION) == {"INGENIO", "ITQ", "I3M", "IBMCP", "CBM"}
    assert "api_key" not in oap.source_url("I1") and "openalex.org" in oap.source_url("I1")


def test_mapper_adds_openalex_people_with_provenance():
    parsed = upv.parse_lines_page(fixture("upv/lineas_IIAMA.html"))
    parsed["researchers"] = ["Gómez Ribelles, José Luis"]
    people, _ = oap.parse_authors(fixture("upv/openalex_authors_CBM.json"))
    parsed["openalex_people"] = [{**p, "source_url": oap.source_url("I4405252572")} for p in people[1:]]
    rec = upv_mapper.to_record("CBM", parsed, url="https://aplicat.upv.es/x", retrieved_at=NOW)
    oa = [r for r in rec.researchers if r.external_id]
    assert len(rec.researchers) == 3 and len(oa) == 2
    assert all(str(r.source_url).startswith("https://api.openalex.org/authors") for r in oa)


class _FakeClient:
    def __init__(self, pages: dict[str, str]):
        self.pages = pages
        self.urls: list[str] = []

    def get_html(self, url: str) -> str:
        self.urls.append(url)
        return self.pages["*" if "cursor=%2A" in url else "next"]


def test_extractor_paginates_and_skips_known_responsibles():
    page1 = json.loads(fixture("upv/openalex_authors_CBM.json"))
    page1["meta"]["next_cursor"] = "abc"
    page2 = {"meta": {"next_cursor": None}, "results": []}
    client = _FakeClient({"*": json.dumps(page1), "next": json.dumps(page2)})
    conn = UPVConnector(client)  # type: ignore[arg-type]
    people = conn._openalex_people("CBM", ["Gómez Ribelles, José Luis"])
    assert len(client.urls) == 2
    assert [p["external_id"] for p in people] == ["openalex:A5017201763", "openalex:A5091287530"]
    assert conn._openalex_people("IIAMA", []) == []  # sin ROR propio: no se asigna nadie


def test_extractor_survives_openalex_failure():
    class _Broken:
        def get_html(self, url: str) -> str:
            raise RuntimeError("429")

    assert UPVConnector(_Broken())._openalex_people("ITQ", []) == []  # type: ignore[arg-type]
