"""Mapper UC3M: dict parseado -> GroupRecord.

external_id = id VIVO (`grp2281`) si la ficha lo enlaza; si no, `uc3m-{id de uc3m.es}`.
"""

from __future__ import annotations

from datetime import datetime

from ..models import GroupRecord, LineRecord, ResearcherRecord


def to_record(uc3m_id: str, parsed: dict, *, url: str, retrieved_at: datetime) -> GroupRecord:
    return GroupRecord(
        university_code="UC3M",
        external_id=parsed["vivo_id"] or f"uc3m-{uc3m_id}",
        name=parsed["name"],
        acronym=parsed["acronym"],
        group_type="group",
        description=None,  # la fuente no publica descripción
        area=parsed["area"],
        website=parsed["website"],
        official_url=url,
        source_url=url,
        retrieved_at=retrieved_at,
        lines=[LineRecord(name=name) for name in parsed["lines"]],
        researchers=[ResearcherRecord(**p) for p in parsed["people"]],
    )
