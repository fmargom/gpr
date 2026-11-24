"""Mapper Dialnet CRIS: dicts parseados -> GroupRecord."""

from __future__ import annotations

from datetime import datetime

from ..models import GroupRecord, LineRecord, ResearcherRecord


def to_record(
    code: str,
    group_id: str,
    listed: dict,
    detail: dict,
    lines: list[str],
    *,
    url: str,
    retrieved_at: datetime,
) -> GroupRecord:
    return GroupRecord(
        university_code=code,
        external_id=group_id,
        name=detail["name"] or listed.get("name", ""),
        acronym=detail["acronym"] or listed.get("acronym"),
        group_type="group",
        description=detail["description"],
        area=detail["area"],
        parent_unit=detail["parent_unit"],
        website=detail["website"],
        official_url=url,
        source_url=url,
        retrieved_at=retrieved_at,
        lines=[LineRecord(name=name) for name in lines],
        researchers=[ResearcherRecord(**p) for p in detail["researchers"]],
    )
