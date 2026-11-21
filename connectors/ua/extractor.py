"""Extractor UA: INNOUA (sectores) -> fichas de grupo en cvnet (deduplicadas por id) + personal (POST)."""

from __future__ import annotations

from datetime import UTC, datetime

from ..base import Connector
from ..models import GroupRecord
from . import mapper, parser

INDEX_URL = "https://innoua.ua.es/es/actividad-investigadora"
PEOPLE_URL = "https://cvnet.cpd.ua.es/Curriculum-breve/Grp/DevuelveInvestigadores"


class UAConnector(Connector):
    code = "UA"

    def __init__(self, client) -> None:
        super().__init__(client)
        self._urls: dict[str, str] = {}

    def discover(self) -> list[str]:
        for sector_url in parser.parse_sector_links(self.client.get_html(INDEX_URL)):
            for gid, url in parser.parse_group_links(self.client.get_html(sector_url)).items():
                self._urls.setdefault(gid, url)  # un grupo aparece en varios sectores
        return sorted(self._urls, key=int)

    def _people_html(self, group_id: str) -> str:
        # La pestaña "Personal investigador" se carga por AJAX (POST JSON); sin caché en disco.
        resp = self.client._request("POST", PEOPLE_URL, json={"CodGrupo": group_id, "idioma": "es"})
        resp.raise_for_status()
        return resp.text

    def extract(self, ref: str) -> GroupRecord:
        url = self._urls[ref]
        parsed = parser.parse_group_page(self.client.get_html(url))
        people = parser.parse_people(self._people_html(ref))
        return mapper.to_record(ref, parsed, people, url=url, retrieved_at=datetime.now(UTC))
