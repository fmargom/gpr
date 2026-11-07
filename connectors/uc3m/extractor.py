"""Extractor UC3M: home de grupos -> 6 áreas -> fichas oficiales (uc3m.es).

No se usa `/dataservice` del Research Portal: está bloqueado en su robots.txt.
"""

from __future__ import annotations

from datetime import UTC, datetime

from ..base import Connector
from ..models import GroupRecord
from . import mapper, parser

HOME_URL = "https://www.uc3m.es/research-groups/home"


class UC3MConnector(Connector):
    code = "UC3M"

    def __init__(self, client) -> None:
        super().__init__(client)
        self._urls: dict[str, str] = {}

    def discover(self) -> list[str]:
        for area_url in parser.parse_area_links(self.client.get_html(HOME_URL)):
            for gid, url in parser.parse_group_links(self.client.get_html(area_url)).items():
                self._urls.setdefault(gid, url)
        return sorted(self._urls)

    def extract(self, ref: str) -> GroupRecord:
        url = self._urls[ref]
        html = self.client.get_html(url)
        return mapper.to_record(ref, parser.parse_group_page(html), url=url, retrieved_at=datetime.now(UTC))
