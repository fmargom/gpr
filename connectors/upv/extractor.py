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


def structure_url(code: str) -> str:
    return f"{BASE}/ficha-estructura/estructura/{quote(code)}"


class UPVConnector(Connector):
    code = "UPV"

    def discover(self) -> list[str]:
        return [s["code"] for s in parser.parse_structure_codes(self.client.get_html(LIST_URL))]

    def extract(self, ref: str) -> GroupRecord:
        url = lines_url(ref)
        parsed = parser.parse_lines_page(self.client.get_html(url))
        # SCRUM-128: oferta de la estructura (servicios de I+D, patentes, software) en su ficha propia.
        capabilities = parser.parse_capabilities(self.client.get_html(structure_url(ref)))
        for cap in capabilities:  # solo los servicios tienen ficha con descripción útil
            if cap["kind"] == "service":
                cap["description"] = parser.parse_service_page(self.client.get_html(cap["url"]))
        parsed["capabilities"] = capabilities
        return mapper.to_record(ref, parsed, url=url, retrieved_at=datetime.now(UTC))
