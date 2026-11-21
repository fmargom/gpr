"""Extractor UPM: API REST del HUB Digital de Innovación (taxonomía `donde`), paginada.

Todo el contenido viene en los listados: no hace falta una petición por grupo.
"""

from __future__ import annotations

import json
from datetime import UTC, datetime

from ..base import Connector
from ..models import GroupRecord
from . import mapper, parser


class UPMConnector(Connector):
    code = "UPM"

    def __init__(self, client) -> None:
        super().__init__(client)
        self._items: dict[str, tuple[dict, str]] = {}

    def discover(self) -> list[str]:
        page = 1
        while True:
            url = parser.page_url(page)
            text = self.client.get_html(url)
            raw = json.loads(text)
            for item in parser.parse_terms_page(text):
                self._items.setdefault(item["id"], (item, url))
            if len(raw) < parser.PER_PAGE:
                break
            page += 1
        return sorted(self._items, key=int)

    def extract(self, ref: str) -> GroupRecord:
        item, url = self._items[ref]
        return mapper.to_record(item, source_url=url, retrieved_at=datetime.now(UTC))
