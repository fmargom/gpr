"""Personas adicionales de la UPV desde OpenAlex (SCRUM-149).

Explora UPV solo nombra a los responsables científicos de proyectos. OpenAlex (abierto, CC0) publica autores con
su última afiliación conocida, y algunas estructuras de la UPV existen como institución propia en ROR/OpenAlex
(hijas de la UPV, ROR 01460j859). Solo para esas estructuras la asignación persona -> unidad es fiable: viene de
la afiliación declarada en las publicaciones del autor, no de una heurística.

Correspondencia estructura Explora -> institución OpenAlex, comprobada a mano por nombre y ROR (2026-11-24):

- INGENIO  Instituto de Gestión de la Innovación y del Conocimiento     ror 02rgtxm82  I4210117240
- ITQ      Instituto (Universitario Mixto) de Tecnología Química        ror 038792a28  I4210135619
- I3M      Instituto de Instrumentación para Imagen Molecular           ror 03p80e845  I4210135990
- IBMCP    Instituto (Univ. Mixto) de Biología Molecular y Celular de Plantas  ror 04zdays56  I4210164699
- CBM      Centro de Biomateriales e Ingeniería Tisular                  ror 03xwwht98  I4405252572

El resto de estructuras (departamentos y demás institutos) no tienen entidad en ROR/OpenAlex: sus autores solo
constan como "UPV" y asignarlos a una unidad exigiría casar cadenas de afiliación libres o temáticas, que no es
fiable. Por eso NO se asignan (decisión documentada en docs/desarrollo/contrato-datos.md).
"""

from __future__ import annotations

import json
from urllib.parse import urlencode

API = "https://api.openalex.org/authors"

#: código de estructura en Explora UPV -> id de institución OpenAlex (ver docstring).
UNIT_INSTITUTION: dict[str, str] = {
    "INGENIO": "I4210117240",
    "ITQ": "I4210135619",
    "I3M": "I4210135990",
    "IBMCP": "I4210164699",
    "CBM": "I4405252572",
}

#: mínimo de trabajos para considerar al autor investigador de la unidad (descarta perfiles residuales).
MIN_WORKS = 3
PER_PAGE = 200
POSITION = "Investigador/a con afiliación reciente a la unidad (OpenAlex)"


def source_url(institution_id: str) -> str:
    """URL pública (sin claves) de la consulta: es la procedencia que se guarda en cada pertenencia."""
    return f"{API}?filter=last_known_institutions.id:{institution_id},works_count:>{MIN_WORKS - 1}"


def page_url(institution_id: str, cursor: str = "*", extra: dict[str, str] | None = None) -> str:
    params = {
        "filter": f"last_known_institutions.id:{institution_id},works_count:>{MIN_WORKS - 1}",
        "select": "id,display_name,display_name_alternatives,orcid,works_count",
        "per-page": str(PER_PAGE),
        "cursor": cursor,
        **(extra or {}),
    }
    return f"{API}?{urlencode(params)}"


def parse_authors(payload: str | dict) -> tuple[list[dict], str | None]:
    """JSON de /authors -> (personas, siguiente cursor). Función pura."""
    data = json.loads(payload) if isinstance(payload, str) else payload
    people = []
    for a in data.get("results", []):
        name = " ".join((a.get("display_name") or "").split())
        if not name or (a.get("works_count") or 0) < MIN_WORKS:
            continue
        people.append(
            {
                "external_id": "openalex:" + a["id"].rsplit("/", 1)[-1],
                "full_name": name,
                "aliases": [name, *(a.get("display_name_alternatives") or [])],
                "profile_url": a.get("orcid") or a["id"],
            }
        )
    return people, (data.get("meta") or {}).get("next_cursor")
