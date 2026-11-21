"""Formato de salida normalizado común a todos los conectores (SCRUM-30).

Cada conector produce `GroupRecord`s. Su estructura sigue el modelo de datos MVP
(docs/modelo-datos/modelo-datos.md): un grupo con sus líneas y sus investigadores.
"""

from __future__ import annotations

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field, HttpUrl, field_validator

GroupType = Literal["group", "institute", "department", "centre", "other"]
Role = Literal["director", "member", "collaborator", "unknown"]
Language = Literal["es", "ca", "en"]


def _blank_to_none(v: str | None) -> str | None:
    """Política de nulos: cadena vacía o solo espacios -> None."""
    if v is None:
        return None
    v = " ".join(v.split())
    return v or None


class _Base(BaseModel):
    model_config = {"str_strip_whitespace": True, "extra": "forbid"}


class LineRecord(_Base):
    name: str = Field(min_length=1)
    description: str | None = None
    category: str | None = None
    external_id: str | None = None
    language: Language | None = None

    _nulls = field_validator("description", "category", "external_id", mode="before")(_blank_to_none)


class ResearcherRecord(_Base):
    full_name: str = Field(min_length=1)
    role: Role = "unknown"
    external_id: str | None = None
    position: str | None = None
    profile_url: HttpUrl | None = None

    _nulls = field_validator("external_id", "position", mode="before")(_blank_to_none)


class GroupRecord(_Base):
    university_code: Literal["UPV", "UV", "UC3M", "UPM"]
    external_id: str = Field(min_length=1)
    name: str = Field(min_length=1)
    acronym: str | None = None
    group_type: GroupType = "group"
    description: str | None = None
    area: str | None = None
    parent_unit: str | None = None
    website: HttpUrl | None = None
    language: Language | None = None
    official_url: HttpUrl
    source_url: HttpUrl
    retrieved_at: datetime
    lines: list[LineRecord] = Field(default_factory=list)
    researchers: list[ResearcherRecord] = Field(default_factory=list)

    _nulls = field_validator("acronym", "description", "area", "parent_unit", mode="before")(_blank_to_none)

    @field_validator("lines")
    @classmethod
    def _unique_lines(cls, lines: list[LineRecord]) -> list[LineRecord]:
        """Clave natural de línea = (grupo, nombre): se descartan duplicados por nombre."""
        seen: set[str] = set()
        out = []
        for line in lines:
            key = line.name.casefold()
            if key not in seen:
                seen.add(key)
                out.append(line)
        return out

    @field_validator("researchers")
    @classmethod
    def _unique_researchers(cls, people: list[ResearcherRecord]) -> list[ResearcherRecord]:
        """Una persona aparece una vez por grupo; si sale dos veces, gana el rol más fuerte."""
        rank = {"director": 0, "member": 1, "collaborator": 2, "unknown": 3}
        best: dict[str, ResearcherRecord] = {}
        for p in people:
            key = p.external_id or p.full_name.casefold()
            if key not in best or rank[p.role] < rank[best[key].role]:
                best[key] = p
        return list(best.values())
