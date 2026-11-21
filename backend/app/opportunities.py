"""/opportunities (contrato SCRUM-99, datos reales SCRUM-108).

Lee la tabla `opportunity` (cargada por pipeline.opportunities) y la afinidad `opportunity_group`
(pipeline.opportunities.affinity). Por defecto solo devuelve oportunidades abiertas o próximas y nunca caducadas
(deadline pasado) salvo `include_expired=true`.
"""

from __future__ import annotations

from datetime import date
from typing import Annotated, Literal

from fastapi import APIRouter, HTTPException, Query, Request
from pydantic import BaseModel, Field

from .embeddings import to_pgvector
from .universities import get_pool

router = APIRouter(tags=["opportunities"])

OpportunityType = Literal["phd", "postdoc", "contract", "grant", "internship", "scholarship", "other"]
OpportunityStatus = Literal["open", "upcoming", "closed"]


class Opportunity(BaseModel):
    id: int
    type: OpportunityType
    title: str
    organization: str | None = None
    description: str | None = None
    eligibility: str | None = None
    level: str | None = None
    location: str | None = None
    deadline: date | None = None
    status: OpportunityStatus
    url: str
    source: str
    group_ids: list[int] = Field(default_factory=list, description="Grupos relacionados (opportunity_group)")
    score: float | None = Field(
        default=None, ge=0, le=1, description="Afinidad con el grupo (group_id) o con el perfil (profile)"
    )


class OpportunitiesResponse(BaseModel):
    total: int
    limit: int
    offset: int
    items: list[Opportunity]


def _like(text: str) -> str:
    return "%" + text.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_") + "%"


@router.get("/opportunities", response_model=OpportunitiesResponse)
def list_opportunities(
    request: Request,
    type: Annotated[list[OpportunityType] | None, Query(description="Uno o varios tipos")] = None,
    level: str | None = Query(default=None, max_length=50, description="grado, master, doctorado, postdoc…"),
    status: Annotated[list[OpportunityStatus] | None, Query(description="Por defecto open y upcoming")] = None,
    include_expired: bool = Query(default=False, description="Incluir las de plazo ya vencido"),
    university: str | None = Query(default=None, max_length=20, description="Código de universidad (UPV, UV…)"),
    location: str | None = Query(default=None, max_length=100, description="Texto en la ubicación"),
    q: str | None = Query(default=None, max_length=200, description="Texto en título, organización y descripción"),
    group_id: int | None = Query(default=None, description="Solo las relacionadas con este grupo (por afinidad)"),
    profile: str | None = Query(
        default=None, max_length=1000, description="Perfil o intereses del estudiante: ordena por afinidad semántica"
    ),
    min_score: float = Query(default=0.0, ge=0, le=1, description="Afinidad mínima con group_id/profile"),
    limit: int = Query(default=20, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
) -> OpportunitiesResponse:
    """Oportunidades (doctorado, postdoc, becas, ayudas…) filtradas y paginadas.

    Orden: por afinidad si se pide `group_id` o `profile`; si no, por plazo (los más próximos primero)."""
    where = ["o.status = ANY(%(status)s)"]
    params: dict = {"status": list(status or ["open", "upcoming"]), "limit": limit, "offset": offset}
    if not include_expired:
        where.append("(o.deadline IS NULL OR o.deadline >= current_date)")
    if type:
        where.append("o.type = ANY(%(type)s)")
        params["type"] = list(type)
    if level and level.strip():
        where.append("f_unaccent(lower(o.level)) = f_unaccent(lower(%(level)s))")
        params["level"] = level.strip()
    if location and location.strip():
        where.append("f_unaccent(o.location) ILIKE f_unaccent(%(location)s)")
        params["location"] = _like(location.strip())
    if q and q.strip():
        where.append("f_unaccent(concat_ws(' ', o.title, o.organization, o.description)) ILIKE f_unaccent(%(q)s)")
        params["q"] = _like(q.strip())
    if university and university.strip():
        # Ligada a un grupo de esa universidad, o convocada por ella (nombre en la organización).
        where.append(
            """EXISTS (SELECT 1 FROM university u WHERE upper(u.code) = upper(%(university)s) AND (
                 EXISTS (SELECT 1 FROM opportunity_group og JOIN research_group rg ON rg.id = og.group_id
                         WHERE og.opportunity_id = o.id AND rg.university_id = u.id)
                 OR f_unaccent(o.organization) ILIKE f_unaccent('%%' || u.name || '%%')))"""
        )
        params["university"] = university.strip()

    score_sql, order = "NULL::real", "o.deadline ASC NULLS LAST, o.id"
    if group_id is not None:
        score_sql = "og_sel.score"
        where.append("og_sel.score >= %(min_score)s")
        order = "og_sel.score DESC, o.deadline ASC NULLS LAST, o.id"
        params.update(group_id=group_id, min_score=min_score)
    if profile and profile.strip():
        embedder = request.app.state.embeddings.get()
        if embedder is None:
            raise HTTPException(503, "Búsqueda semántica no disponible (modelo de embeddings sin cargar)")
        params["qvec"] = to_pgvector(embedder.encode_query(profile.strip()))
        params["min_score"] = min_score
        sim = "(1 - (o.embedding <=> %(qvec)s::vector))::real"
        where.append(f"o.embedding IS NOT NULL AND {sim} >= %(min_score)s")
        if group_id is None:
            score_sql = sim
            order = f"{sim} DESC, o.id"
    join = (
        "JOIN opportunity_group og_sel ON og_sel.opportunity_id = o.id AND og_sel.group_id = %(group_id)s"
        if group_id is not None
        else ""
    )
    base = f"FROM opportunity o {join} WHERE {' AND '.join(where)}"
    sql = f"""
        SELECT o.id, o.type, o.title, o.organization, o.description, o.eligibility, o.level, o.location,
               o.deadline, o.status, o.url, o.source, {score_sql} AS score,
               coalesce((SELECT array_agg(og.group_id ORDER BY og.score DESC) FROM opportunity_group og
                         WHERE og.opportunity_id = o.id), '{{}}') AS group_ids,
               count(*) OVER () AS total
        {base}
        ORDER BY {order}
        LIMIT %(limit)s OFFSET %(offset)s"""
    with get_pool(request).connection() as conn:
        rows = conn.execute(sql, params).fetchall()
        total = rows[0]["total"] if rows else conn.execute(f"SELECT count(*) AS n {base}", params).fetchone()["n"]
    items = []
    for r in rows:
        r.pop("total")
        if r["score"] is not None:
            r["score"] = min(1.0, max(0.0, float(r["score"])))
        items.append(Opportunity(**r))
    return OpportunitiesResponse(total=total, limit=limit, offset=offset, items=items)


@router.get("/groups/{group_id}/opportunities", response_model=OpportunitiesResponse)
def group_opportunities(
    request: Request,
    group_id: int,
    include_expired: bool = False,
    limit: int = Query(default=20, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
) -> OpportunitiesResponse:
    """Atajo: oportunidades abiertas/próximas relacionadas con el grupo, por afinidad."""
    return list_opportunities(
        request, type=None, level=None, status=None, include_expired=include_expired, university=None,
        location=None, q=None, group_id=group_id, profile=None, min_score=0.0, limit=limit, offset=offset,
    )  # fmt: skip
