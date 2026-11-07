"""Endpoint /search (SCRUM-79): búsqueda léxica (SCRUM-41) con filtros (SCRUM-42, tipo de grupo: SCRUM-64)."""

from __future__ import annotations

from typing import Annotated, Literal

from fastapi import APIRouter, Query, Request
from pydantic import BaseModel, Field

from .db import DatabaseUnavailable

router = APIRouter()

UniversityCode = Literal["UPV", "UV", "UC3M"]
GroupType = Literal["group", "institute", "department", "centre", "other"]
MatchedField = Literal["group.name", "group.description", "group.area", "line.name", "line.description"]


class MatchedLine(BaseModel):
    line_id: int
    name: str
    score: float


class SearchResult(BaseModel):
    group_id: int
    group_name: str
    acronym: str | None
    group_type: str
    university_code: str
    university_name: str
    city: str
    official_url: str
    score: float
    matched_fields: list[MatchedField] = Field(description="Evidencia: campos donde coincide la consulta")
    matched_lines: list[MatchedLine] = Field(description="Hasta 3 líneas del grupo que mejor coinciden")


class SearchResponse(BaseModel):
    query: str
    mode: Literal["lexical"] = "lexical"
    total: int
    limit: int
    offset: int
    results: list[SearchResult]


SQL = """
SELECT group_id, group_name, acronym, group_type, university_code, university_name, city, official_url,
       score, matched_fields, matched_lines, total_count
FROM search_lexical(%(q)s, %(universities)s, %(cities)s, %(limit)s, %(offset)s, %(group_types)s)
"""


@router.get("/search", response_model=SearchResponse, summary="Búsqueda léxica de grupos y líneas")
def search(
    request: Request,
    q: Annotated[str, Query(min_length=2, max_length=200, description="Texto libre")],
    university: Annotated[list[UniversityCode] | None, Query(description="Filtrar por universidad")] = None,
    city: Annotated[
        list[Annotated[str, Field(min_length=2, max_length=60)]] | None, Query(description="Filtrar por ciudad")
    ] = None,
    group_type: Annotated[
        list[GroupType] | None, Query(description="Filtrar por tipo (grupo, instituto, departamento, centro)")
    ] = None,
    limit: Annotated[int, Query(ge=1, le=50)] = 10,
    offset: Annotated[int, Query(ge=0, le=1000)] = 0,
) -> SearchResponse:
    q = " ".join(q.split())
    pool = request.app.state.pool
    if pool is None:
        raise DatabaseUnavailable("DATABASE_URL no configurada")
    try:
        with pool.connection() as conn:
            rows = conn.execute(
                SQL,
                {
                    "q": q,
                    "universities": university,
                    "cities": city,
                    "group_types": group_type,
                    "limit": limit,
                    "offset": offset,
                },
            ).fetchall()
    except Exception as exc:  # psycopg / pool timeout
        raise DatabaseUnavailable(str(exc)) from exc

    total = rows[0]["total_count"] if rows else 0
    return SearchResponse(
        query=q,
        total=total,
        limit=limit,
        offset=offset,
        results=[SearchResult(**{k: v for k, v in r.items() if k != "total_count"}) for r in rows],
    )
