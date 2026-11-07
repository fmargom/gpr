"""Extractor UPV: descubre los códigos de estructura y descarga su ficha de líneas."""

from __future__ import annotations

from datetime import UTC, datetime
from urllib.parse import quote

from ..base import Connector
from ..models import GroupRecord
from . import mapper, parser

BASE = "https://aplicat.upv.es/exploraupv"
LIST_URL = f"{BASE}/buscador.xhtml?tipo=linea_investigacion&reset_filters=S&search_query="


def lines_url(code: str) -> str:
    return f"{BASE}/ficha-investigacion/linea_investigacion/{quote(code)}"


class UPVConnector(Connector):
    code = "UPV"

    def discover(self) -> list[str]:
        return [s["code"] for s in parser.parse_structure_codes(self.client.get_html(LIST_URL))]

    def extract(self, ref: str) -> GroupRecord:
        url = lines_url(ref)
        html = self.client.get_html(url)
        return mapper.to_record(ref, parser.parse_lines_page(html), url=url, retrieved_at=datetime.now(UTC))
