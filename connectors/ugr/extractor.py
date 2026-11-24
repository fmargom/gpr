"""Extractor UGR: portada -> listados por sección (paginados) -> fichas (deduplicadas por slug)."""

from __future__ import annotations

import logging
from datetime import UTC, datetime

import httpx

from ..base import Connector
from ..http import RobotsDisallowed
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
        self._directors: dict[str, str] | None = None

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

    def directors(self) -> dict[str, str]:
        """Responsables por código PAIDI (datos abiertos UGR). Si la descarga falla, se sigue sin ellos."""
        if self._directors is None:
            try:
                resp = self.client._request("GET", parser.DIRECTORS_CSV_URL)
                resp.raise_for_status()
                self._directors = parser.parse_directors(parser.decode_csv(resp.content))
            except (httpx.HTTPError, RobotsDisallowed) as exc:
                log.warning("[UGR] CSV de responsables no disponible (%r)", exc)
                self._directors = {}
        return self._directors

    def extract(self, ref: str) -> GroupRecord:
        url = self._urls[ref]
        parsed = parser.parse_group_page(self.client.get_html(url))
        director = self.directors().get(parsed["code"]) if parsed["code"] else None
        return mapper.to_record(ref, parsed, url=url, retrieved_at=datetime.now(UTC), director=director)
