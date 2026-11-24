"""Mapper UPV: dict parseado -> GroupRecord. En UPV el "grupo" es la estructura (decisión D-11)."""

from __future__ import annotations

from datetime import datetime

from ..models import CapabilityRecord, GroupRecord, GroupType, LineRecord, ResearcherRecord
from . import openalex_people


def group_type_from_name(name: str) -> GroupType:
    n = name.casefold()
    if n.startswith(("instituto", "institut")):
        return "institute"
    if n.startswith(("departamento", "departament")):
        return "department"
    if n.startswith("centro"):
        return "centre"
    return "other"


def _title_case_category(cat: str | None) -> str | None:
    # El portal da los ámbitos en MAYÚSCULAS ("CALIDAD DE AGUAS"); se normalizan.
    if not cat:
        return None
    return cat.capitalize() if cat.isupper() else cat


def to_record(code: str, parsed: dict, *, url: str, retrieved_at: datetime) -> GroupRecord:
    website = parsed.get("website")
    if website and not website.startswith(("http://", "https://")):
        website = "http://" + website
    return GroupRecord(
        university_code="UPV",
        external_id=code,
        name=parsed["name"],
        group_type=group_type_from_name(parsed["name"]),
        description=None,  # Explora no publica descripción de la estructura
        website=website,
        official_url=url,
        source_url=url,
        retrieved_at=retrieved_at,
        lines=[
            LineRecord(
                name=line["name"],
                description=line["description"],
                category=_title_case_category(line["category"]),
            )
            for line in parsed["lines"]
        ],
        # SCRUM-138: Explora solo nombra a los responsables científicos de los proyectos de la estructura.
        researchers=[
            ResearcherRecord(full_name=name, role="member", position="Responsable científico de proyecto")
            for name in parsed.get("researchers", [])
        ]
        # SCRUM-149: autores OpenAlex con última afiliación en la unidad (solo unidades con ROR propio).
        + [
            ResearcherRecord(
                full_name=p["full_name"],
                role="member",
                external_id=p["external_id"],
                position=openalex_people.POSITION,
                profile_url=p["profile_url"],
                source_url=p["source_url"],
            )
            for p in parsed.get("openalex_people", [])
        ],
        capabilities=[
            CapabilityRecord(
                name=_title_case_category(c["name"]),  # muchas patentes vienen en MAYÚSCULAS
                kind=c["kind"],
                description=c.get("description"),
                source_url=c.get("url"),
            )
            for c in parsed.get("capabilities", [])
        ],
    )
