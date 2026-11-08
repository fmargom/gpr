"""Endpoint /recommend (SCRUM-59) y recomendador base (SCRUM-11/49).

El ranking lo hace siempre el recomendador (hoy, la búsqueda léxica `search_lexical`); el LLM nunca
ordena ni inventa resultados. Cada recomendación lleva evidencia estructurada (campos y líneas que
coinciden) y la URL oficial de la fuente.
"""

from __future__ import annotations

import json
from typing import Annotated, Literal

from fastapi import APIRouter, Request
from pydantic import BaseModel, Field, field_validator

from .db import DatabaseUnavailable
from .search import GroupType, MatchedField, MatchedLine, UniversityCode, lexical_search

router = APIRouter()

Affinity = Literal["alta", "media", "baja"]

FIELD_LABEL = {
    "group.name": "el nombre del grupo",
    "group.description": "la descripción del grupo",
    "group.area": "el área",
    "line.name": "sus líneas de investigación",
    "line.description": "la descripción de sus líneas",
}


class Recommendation(BaseModel):
    group_id: int
    group_name: str
    acronym: str | None
    group_type: str
    university_code: str
    university_name: str
    city: str
    official_url: str
    score: float
    affinity: Affinity = Field(description="Relativa al mejor resultado: ≥66 % alta, ≥33 % media")
    explanation: str = Field(description="Por qué encaja, a partir de la evidencia (no la redacta el LLM)")
    tags: list[str]
    matched_fields: list[MatchedField]
    matched_lines: list[MatchedLine]


class RecommendRequest(BaseModel):
    q: Annotated[str, Field(min_length=2, max_length=500, description="Intereses, tema o perfil")]
    university: list[UniversityCode] | None = None
    city: list[Annotated[str, Field(min_length=2, max_length=60)]] | None = None
    group_type: list[GroupType] | None = None
    limit: Annotated[int, Field(ge=1, le=20)] = 5

    @field_validator("q")
    @classmethod
    def _normalize(cls, v: str) -> str:
        v = " ".join(v.split())
        if len(v) < 2:
            raise ValueError("la consulta debe tener al menos 2 caracteres")
        return v


class RecommendResponse(BaseModel):
    query: str
    total: int
    mode: Literal["lexical"] = "lexical"
    recommendations: list[Recommendation]


def affinity(score: float, top: float) -> Affinity:
    ratio = score / top if top > 0 else 0
    return "alta" if ratio >= 0.66 else "media" if ratio >= 0.33 else "baja"


def explain(matched_fields: list[str], matched_lines: list[dict]) -> str:
    if matched_lines:
        names = " y ".join(f"«{ml['name']}»" for ml in matched_lines[:2])
        return f"Trabaja en {names}."
    labels = [FIELD_LABEL[f] for f in matched_fields if f in FIELD_LABEL]
    return f"Tu consulta coincide con {', '.join(labels)}." if labels else "Coincide con tu consulta."


def to_recommendations(rows: list[dict]) -> list[Recommendation]:
    top = rows[0]["score"] if rows else 0
    out = []
    for r in rows:
        lines = r["matched_lines"] or []
        out.append(
            Recommendation(
                **{k: v for k, v in r.items() if k != "total_count"},
                affinity=affinity(r["score"], top),
                explanation=explain(r["matched_fields"] or [], lines),
                tags=[ml["name"] for ml in lines[:3]],
            )
        )
    return out


def recommend_rows(pool, q: str, *, universities=None, cities=None, group_types=None, limit: int = 5) -> list[dict]:
    return lexical_search(pool, q, universities=universities, cities=cities, group_types=group_types, limit=limit)


CONCEPTS_SQL = """
SELECT group_id, group_name, acronym, group_type, university_code, university_name, city, official_url,
       score, concepts_matched, cooccurrence, matched_fields, matched_lines, total_count
FROM search_concepts(%(concepts)s::jsonb, %(universities)s, %(cities)s, %(limit)s, %(group_types)s)
"""


def recommend_by_concepts(
    pool, concepts: list[list[str]], *, universities=None, cities=None, group_types=None, limit: int = 5
) -> list[dict]:
    """Ranking para consultas con varias facetas ("ciencia de datos" + "aviación"): `search_concepts`
    (db/search.sql) prioriza los grupos que cubren más conceptos y, entre ellos, los que tienen una
    misma línea que los combina. Así un instituto grande no gana solo por tener muchas líneas."""
    if pool is None:
        raise DatabaseUnavailable("DATABASE_URL no configurada")
    params = {
        "concepts": json.dumps(concepts, ensure_ascii=False),
        "universities": universities,
        "cities": cities,
        "group_types": group_types,
        "limit": limit,
    }
    try:
        with pool.connection() as conn:
            rows = conn.execute(CONCEPTS_SQL, params).fetchall()
    except Exception as exc:
        raise DatabaseUnavailable(str(exc)) from exc
    return [{k: v for k, v in r.items() if k not in ("concepts_matched", "cooccurrence")} for r in rows]


@router.post("/recommend", response_model=RecommendResponse, summary="Grupos recomendados con evidencia")
def recommend(request: Request, body: RecommendRequest) -> RecommendResponse:
    rows = recommend_rows(
        request.app.state.pool,
        body.q,
        universities=body.university,
        cities=body.city,
        group_types=body.group_type,
        limit=body.limit,
    )
    return RecommendResponse(
        query=body.q, total=rows[0]["total_count"] if rows else 0, recommendations=to_recommendations(rows)
    )
