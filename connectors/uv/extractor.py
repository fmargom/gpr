"""Extractor UV: índice -> 6 áreas -> subáreas -> fichas de grupo (deduplicadas por id)."""

from __future__ import annotations

from datetime import UTC, datetime

from ..base import Connector
from ..models import GroupRecord
from . import mapper, parser

INDEX_URL = "https://www.uv.es/oferta-cientific-tecnologica/ca/grups-investigacio.html"


class UVConnector(Connector):
    code = "UV"

    def __init__(self, client) -> None:
        super().__init__(client)
        self._urls: dict[str, str] = {}

    def discover(self) -> list[str]:
        areas = parser.parse_subarea_links(self.client.get_html(INDEX_URL))
        subareas: set[str] = set()
        for area_url in areas:  # cada página de área enlaza todas sus subáreas
            subareas.update(parser.parse_subarea_links(self.client.get_html(area_url)))
        for sub_url in sorted(subareas):
            for gid, url in parser.parse_group_links(self.client.get_html(sub_url)).items():
                self._urls.setdefault(gid, url)
        return sorted(self._urls)

    def extract(self, ref: str) -> GroupRecord:
        url = self._urls[ref]
        html = self.client.get_html(url)
        return mapper.to_record(ref, parser.parse_group_page(html), url=url, retrieved_at=datetime.now(UTC))
