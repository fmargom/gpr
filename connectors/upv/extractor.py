"""Extractor UPV: descubre los códigos de estructura y descarga su ficha de líneas."""

from __future__ import annotations

import logging
import os
from datetime import UTC, datetime
from urllib.parse import quote

from ..base import Connector
from ..models import GroupRecord
from . import mapper, openalex_people, parser

log = logging.getLogger(__name__)

BASE = "https://aplicat.upv.es/exploraupv"
LIST_URL = f"{BASE}/buscador.xhtml?tipo=linea_investigacion&reset_filters=S&search_query="


def lines_url(code: str) -> str:
    return f"{BASE}/ficha-investigacion/linea_investigacion/{quote(code)}"


def structure_url(code: str) -> str:
    return f"{BASE}/ficha-estructura/estructura/{quote(code)}"


def project_url(project_id: str) -> str:
    return f"{BASE}/ficha-proyecto/proyecto/{quote(project_id)}"


# SCRUM-138: nº máximo de fichas de proyecto (las más recientes) leídas por estructura para obtener
# sus responsables científicos. Acota la carga sobre el portal (~67 estructuras x 15 peticiones).
MAX_PROJECTS = 15


class UPVConnector(Connector):
    code = "UPV"

    def discover(self) -> list[str]:
        return [s["code"] for s in parser.parse_structure_codes(self.client.get_html(LIST_URL))]

    def extract(self, ref: str) -> GroupRecord:
        url = lines_url(ref)
        parsed = parser.parse_lines_page(self.client.get_html(url))
        # SCRUM-128: oferta de la estructura (servicios de I+D, patentes, software) en su ficha propia.
        structure_html = self.client.get_html(structure_url(ref))
        capabilities = parser.parse_capabilities(structure_html)
        for cap in capabilities:  # solo los servicios tienen ficha con descripción útil
            if cap["kind"] == "service":
                cap["description"] = parser.parse_service_page(self.client.get_html(cap["url"]))
        parsed["capabilities"] = capabilities
        # SCRUM-138: responsables científicos de los proyectos más recientes (sin duplicados, en orden).
        names: dict[str, None] = {}
        for pid in parser.parse_project_ids(structure_html)[:MAX_PROJECTS]:
            for name in parser.parse_project_responsibles(self.client.get_html(project_url(pid))):
                names.setdefault(name)
        parsed["researchers"] = list(names)
        # SCRUM-149: autores OpenAlex cuya última afiliación es la propia unidad (solo unidades con ROR propio).
        parsed["openalex_people"] = self._openalex_people(ref, list(names))
        return mapper.to_record(ref, parsed, url=url, retrieved_at=datetime.now(UTC))

    def _openalex_people(self, ref: str, responsibles: list[str]) -> list[dict]:
        inst = openalex_people.UNIT_INSTITUTION.get(ref)
        if not inst:
            return []
        from pipeline.enrich_openalex import _norm, name_compatible  # import diferido: evita ciclo conectores->pipeline

        extra = {
            k: v
            for k, v in (("mailto", os.environ.get("OPENALEX_MAILTO")), ("api_key", os.environ.get("OPENALEX_API_KEY")))
            if v
        }
        people: list[dict] = []
        cursor: str | None = "*"
        try:
            while cursor:
                page, cursor = openalex_people.parse_authors(
                    self.client.get_html(openalex_people.page_url(inst, cursor, extra))
                )
                people.extend(page)
        except Exception:  # OpenAlex caído o sin presupuesto: la estructura se extrae igual, sin estas personas
            log.warning("[UPV] %s: OpenAlex no disponible; se omiten sus autores", ref, exc_info=True)
            return []
        # Si ya figura como responsable de proyecto, no se duplica con otra clave.
        resp = [_norm(n) for n in responsibles]
        kept = [p for p in people if not any(name_compatible(r, p["aliases"]) for r in resp)]
        log.info("[UPV] %s: %d autores OpenAlex (%d ya eran responsables)", ref, len(kept), len(people) - len(kept))
        for p in kept:
            p["source_url"] = openalex_people.source_url(inst)
        return kept
