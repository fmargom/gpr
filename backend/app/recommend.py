"""Endpoint /recommend (SCRUM-59) sobre el motor de recomendación (SCRUM-11, backend/app/ranking.py).

Cada recomendación lleva el score total y su desglose por variable (SCRUM-47), la evidencia estructurada
(líneas que coinciden, skills que encajan, ubicación) y la URL oficial de la fuente (SCRUM-49). El texto de
`explanation` se compone a partir de esa evidencia: no lo redacta el LLM.
"""

from __future__ import annotations

from typing import Annotated, Literal

from fastapi import APIRouter, Request
from pydantic import BaseModel, Field, field_validator

from .ranking import (
    STRUCTURE_FACTOR,
    WEIGHTS,
    WEIGHTS_VERSION,
    Affinity,
    City,
    Components,
    Evidence,
    Profile,
    Ranked,
    RankResult,
    affinity_of,
    rank,
)
from .search import GroupType, MatchedField, MatchedLine, UniversityCode

router = APIRouter()


class Recommendation(BaseModel):
    group_id: int
    group_name: str
    acronym: str | None
    group_type: str
    university_code: str
    university_name: str
    city: str
    official_url: str
    score: float = Field(description="Score total entre 0 y 1 (media ponderada de las variables aplicables)")
    affinity: Affinity = Field(description="alta ≥ 0,60 · media ≥ 0,40 · baja (sin embeddings: relativa al mejor)")
    components: Components = Field(description="Valor de cada variable del ranking (null = no aplica al perfil)")
    contributions: dict[str, float] = Field(description="Aportación de cada variable al score (suman el score)")
    structure_factor: float = Field(
        default=1.0, description="Factor aplicado al score: < 1 en institutos, departamentos y centros (SCRUM-109)"
    )
    explanation: str = Field(description="Por qué encaja, a partir de la evidencia (no la redacta el LLM)")
    tags: list[str]
    matched_fields: list[MatchedField]
    matched_lines: list[MatchedLine]
    evidence: Evidence


class RecommendRequest(BaseModel):
    q: Annotated[str, Field(min_length=2, max_length=500, description="Intereses, tema o perfil")]
    university: list[UniversityCode] | None = None
    city: list[Annotated[str, Field(min_length=2, max_length=60)]] | None = Field(
        default=None, description="Filtro estricto por ciudad (para una preferencia, usar preferred_city)"
    )
    group_type: list[GroupType] | None = None
    limit: Annotated[int, Field(ge=1, le=20)] = 5
    # Perfil (SCRUM-48): ajusta el orden, no filtra
    skills: Annotated[list[Annotated[str, Field(min_length=1, max_length=60)]], Field(max_length=12)] = []
    preferred_city: list[City] = []
    mobility: bool | None = None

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
    mode: Literal["lexical", "hybrid"]
    weights_version: str = WEIGHTS_VERSION
    weights: dict[str, float] = Field(
        default=WEIGHTS,
        description="Peso de cada variable (0 = desactivada); se renormalizan sobre las aplicables",
    )
    structure_factor: float = Field(
        default=STRUCTURE_FACTOR, description="Factor que multiplica el score de institutos/departamentos/centros"
    )
    recommendations: list[Recommendation]


def _join(items: list[str]) -> str:
    return items[0] if len(items) == 1 else ", ".join(items[:-1]) + " y " + items[-1]


STRUCTURE_LABELS = {
    "institute": "un instituto",
    "department": "un departamento",
    "centre": "un centro",
    "other": "una estructura amplia",
}


def explain(r: Ranked) -> str:
    """Frase(s) a partir de la evidencia estructurada: líneas, skills y ubicación."""
    ev, parts = r.evidence, []
    if ev.lines:
        parts.append(f"Trabaja en {_join([f'«{ln.name}»' for ln in ev.lines[:2]])}.")
        kws = list(dict.fromkeys(k for ln in ev.lines for k in ln.keywords))
        if kws:  # SCRUM-136
            parts.append(f"Coincide por palabra clave: {_join(kws[:3])}.")
    elif r.matched_fields:
        parts.append("Tu consulta coincide con la descripción del grupo.")
    else:
        parts.append("Su temática es afín a tu consulta.")
    matched = [s for s in ev.skills if s.matched]
    if matched:
        detail = [f"{s.skill} («{s.line}»)" if s.line else s.skill for s in matched[:3]]
        parts.append(f"Encaja con tus skills: {_join(detail)}.")
    if ev.location:
        if ev.location.preferred:
            parts.append(f"Está en {ev.location.city}, tu ciudad preferida.")
        elif ev.location.mobility is False:
            parts.append(f"Está en {ev.location.city}, fuera de tu ciudad preferida.")
        else:
            parts.append(f"Está en {ev.location.city}: implicaría desplazarte.")
    if r.structure_factor < 1:
        kind = STRUCTURE_LABELS.get(r.group_type, "una estructura amplia")
        parts.append(f"Es {kind}, no un grupo concreto: su afinidad se rebaja para dar prioridad a los grupos.")
    return " ".join(parts)


def _affinity(score: float, top: float, mode: str) -> Affinity:
    """Con embeddings el score es absoluto (0–1). En el modo degradado (solo léxico) los valores son bajos por
    construcción, así que la afinidad es relativa al mejor resultado, como en el Sprint 1."""
    if mode != "lexical":
        return affinity_of(score)
    ratio = score / top if top > 0 else 0
    return "alta" if ratio >= 0.66 else "media" if ratio >= 0.33 else "baja"


def to_recommendations(result: RankResult) -> list[Recommendation]:
    top = result.results[0].score if result.results else 0.0
    return [
        Recommendation(
            **r.model_dump(exclude={"evidence", "matched_fields", "components"}),
            components=r.components,
            affinity=_affinity(r.score, top, result.mode),
            explanation=explain(r),
            tags=[ln.name for ln in r.evidence.lines[:3]],
            matched_fields=[*r.matched_fields, *(["semantic"] if (r.components.semantic or 0) >= 0.5 else [])],
            matched_lines=[MatchedLine(**ln.model_dump()) for ln in r.evidence.lines],
            evidence=r.evidence,
        )
        for r in result.results
    ]


@router.post("/recommend", response_model=RecommendResponse, summary="Grupos recomendados con score y evidencia")
def recommend(request: Request, body: RecommendRequest) -> RecommendResponse:
    profile = Profile(
        interest_area=body.q[:300], skills=body.skills, preferred_cities=body.preferred_city, mobility=body.mobility
    )
    result = rank(
        request.app.state.pool,
        request.app.state.embeddings.get(),
        query=body.q,
        profile=profile,
        universities=body.university,
        cities=body.city,
        group_types=body.group_type,
        limit=body.limit,
    )
    return RecommendResponse(
        query=body.q, total=result.total, mode=result.mode, recommendations=to_recommendations(result)
    )
