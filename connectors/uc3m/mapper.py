"""Mapper UC3M: dict parseado -> GroupRecord.

external_id = `uc3m-{id de la ficha en uc3m.es}`. NO se usa el id VIVO (`grp2281`) como clave: alguna
ficha oficial enlaza un grupo VIVO equivocado (p.ej. dos grupos distintos apuntan a grp2172).
"""

from __future__ import annotations

from datetime import datetime

from ..models import GroupRecord, LineRecord, ResearcherRecord


def to_record(uc3m_id: str, parsed: dict, *, url: str, retrieved_at: datetime) -> GroupRecord:
    return GroupRecord(
        university_code="UC3M",
        external_id=f"uc3m-{uc3m_id}",
        name=parsed["name"],
        acronym=parsed["acronym"],
        group_type="group",
        description=None,  # la fuente no publica descripción
        area=parsed["area"],
        website=parsed["website"],
        official_url=url,
        source_url=url,
        retrieved_at=retrieved_at,
        lines=[LineRecord(**line) for line in parsed["lines"]],
        researchers=[ResearcherRecord(**p) for p in parsed["people"]],
    )
