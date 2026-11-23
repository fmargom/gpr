"""Mapper UV: dict parseado -> GroupRecord."""

from __future__ import annotations

from datetime import datetime

from ..models import CapabilityRecord, GroupRecord, LineRecord, ResearcherRecord


def to_record(group_id: str, parsed: dict, *, url: str, retrieved_at: datetime) -> GroupRecord:
    return GroupRecord(
        university_code="UV",
        external_id=group_id,
        name=parsed["name"],
        acronym=parsed["acronym"],
        group_type="group",
        description=parsed["description"],
        area=parsed["area"],
        official_url=url,
        source_url=url,
        retrieved_at=retrieved_at,
        lines=[LineRecord(**line) for line in parsed["lines"] if line["name"]],
        researchers=[ResearcherRecord(**p) for p in parsed["people"]],
        capabilities=[CapabilityRecord(**c) for c in parsed.get("capabilities", []) if (c.get("name") or "").strip()],
    )
