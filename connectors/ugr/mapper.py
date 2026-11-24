"""Mapper UGR: dict parseado -> GroupRecord."""

from __future__ import annotations

from datetime import datetime

from ..models import GroupRecord, LineRecord


def to_record(group_id: str, parsed: dict, *, url: str, retrieved_at: datetime) -> GroupRecord:
    return GroupRecord(
        university_code="UGR",
        external_id=group_id,
        name=parsed["name"],
        acronym=parsed["code"],  # código PAIDI (p.ej. TIC-216), si lo hay
        group_type="group",
        description=parsed["description"],
        area=parsed["area"],
        language="es",
        official_url=url,
        source_url=url,
        retrieved_at=retrieved_at,
        lines=[LineRecord(**line, language="es") for line in parsed["lines"] if line["name"]],
        researchers=[],  # el portal no publica los miembros del grupo
    )
