"""Mapper UPM: dict parseado -> GroupRecord."""

from __future__ import annotations

from datetime import datetime

from ..models import GroupRecord, LineRecord, ResearcherRecord


def to_record(parsed: dict, *, source_url: str, retrieved_at: datetime) -> GroupRecord:
    return GroupRecord(
        university_code="UPM",
        external_id=parsed["id"],
        name=parsed["name"],
        acronym=parsed["acronym"],
        group_type=parsed["group_type"],
        description=parsed["description"],
        website=parsed["website"],
        language="es",
        official_url=parsed["url"] or source_url,
        source_url=source_url,
        retrieved_at=retrieved_at,
        lines=[LineRecord(name=n, language="es") for n in parsed["lines"]],
        researchers=[ResearcherRecord(**p) for p in parsed["people"]],
    )
