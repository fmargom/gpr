"""Extractor Dialnet CRIS: listado alfabético -> ficha + pestaña de líneas de cada grupo.

Un mismo código sirve para todas las universidades sobre Dialnet CRIS; cada una es una subclase
con su `code` y `base_url` (se registran solas, SCRUM-126). Dialnet limita el acceso intensivo
(HTTP 503 "Uuups!"), así que se fuerza un intervalo mínimo de `MIN_INTERVAL` s por host.
"""

from __future__ import annotations

from datetime import UTC, datetime
from urllib.parse import urlsplit

from ..base import Connector
from ..models import GroupRecord
from . import mapper, parser

MIN_INTERVAL = 5.0


class DialnetCRISConnector(Connector):
    base_url: str

    def __init__(self, client) -> None:
        super().__init__(client)
        host = urlsplit(self.base_url).netloc
        current = client.host_intervals.get(host, client.min_interval)
        client.host_intervals[host] = max(current, MIN_INTERVAL)
        self._listed: dict[str, dict] = {}

    def discover(self) -> list[str]:
        html = self.client.get_html(f"{self.base_url}/grupos/listado_todos_alfabetico")
        self._listed = parser.parse_group_list(html)
        return sorted(self._listed, key=int)

    def extract(self, ref: str) -> GroupRecord:
        url = f"{self.base_url}/grupos/{ref}/detalle"
        detail = parser.parse_group_detail(self.client.get_html(url), self.base_url)
        lines = []
        if detail["has_lines"]:
            lines = parser.parse_lines(self.client.get_html(f"{self.base_url}/grupos/{ref}/lineas"))
        listed = self._listed.get(ref, {})
        return mapper.to_record(self.code, ref, listed, detail, lines, url=url, retrieved_at=datetime.now(UTC))


class UniRiojaConnector(DialnetCRISConnector):
    code = "UNIRIOJA"
    base_url = "https://investigacion.unirioja.es"


class UAHConnector(DialnetCRISConnector):
    code = "UAH"
    base_url = "https://portalcientifico.uah.es"


class ULEConnector(DialnetCRISConnector):
    code = "ULE"
    base_url = "https://portalcientifico.unileon.es"


class UBUConnector(DialnetCRISConnector):
    code = "UBU"
    base_url = "https://investigacion.ubu.es"
