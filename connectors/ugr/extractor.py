"""Extractor UGR: portada -> listados por sección (paginados) -> fichas (deduplicadas por slug)."""

from __future__ import annotations

import logging
from datetime import UTC, datetime

import httpx

from ..base import Connector
from ..models import GroupRecord
from . import mapper, parser

log = logging.getLogger(__name__)

HOME_URL = f"{parser.BASE}/"
MAX_PAGES = 50  # salvaguarda contra bucles de paginación


class UGRConnector(Connector):
    code = "UGR"

    def __init__(self, client) -> None:
        super().__init__(client)
        self._urls: dict[str, str] = {}

    def discover(self) -> list[str]:
        # Un mismo grupo aparece en varias secciones (áreas PAIDI y sectores): se deduplica por slug.
        for section in parser.parse_sections(self.client.get_html(HOME_URL)):
            for page in range(1, MAX_PAGES + 1):
                url = section if page == 1 else f"{section}?page={page}"
                try:
                    groups, has_next = parser.parse_listing(self.client.get_html(url))
                except httpx.HTTPError as exc:  # sección sin listado (404) o lenta: se salta
                    log.warning("[UGR] listado no disponible %s (%r)", url, exc)
                    break
                for gid, gurl in groups.items():
                    self._urls.setdefault(gid, gurl)
                if not has_next:
                    break
        return sorted(self._urls)

    def extract(self, ref: str) -> GroupRecord:
        url = self._urls[ref]
        html = self.client.get_html(url)
        return mapper.to_record(ref, parser.parse_group_page(html), url=url, retrieved_at=datetime.now(UTC))
