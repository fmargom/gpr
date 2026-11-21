"""Contrato de /opportunities (SCRUM-99): STUB con datos fijos realistas.

Los campos siguen la tabla `opportunity` (SCRUM-98). `group_id` filtra por `opportunity_group` y `q` busca
en título, organización y descripción (sin distinguir mayúsculas ni acentos).
"""

from __future__ import annotations

import unicodedata
from datetime import date
from typing import Literal

from fastapi import APIRouter, Query
from pydantic import BaseModel, Field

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
    score: float | None = Field(default=None, ge=0, le=1, description="Afinidad con el grupo pedido, si hay group_id")


class OpportunitiesResponse(BaseModel):
    total: int
    items: list[Opportunity]


_SCORES: dict[tuple[int, int], float] = {(1, 101): 0.86, (2, 404): 0.91, (3, 202): 0.78, (4, 101): 0.64}

OPPORTUNITIES: list[Opportunity] = [
    Opportunity(
        id=1, type="phd", title="Contrato predoctoral FPI en modelización hidrológica y cambio climático",
        organization="Agencia Estatal de Investigación", level="doctorado", location="Valencia",
        description="Tesis doctoral sobre modelos hidrológicos distribuidos y escenarios climáticos.",
        eligibility="Máster oficial finalizado antes de la incorporación.", deadline=date(2027, 1, 15),
        status="open", url="https://www.aei.gob.es/convocatorias/fpi-2026", source="aei", group_ids=[101],
    ),
    Opportunity(
        id=2, type="postdoc", title="Postdoctoral researcher in speech and language technologies",
        organization="EURAXESS / Universitat Politècnica de València", level="postdoc", location="Valencia",
        description="Two-year position on multilingual machine translation and speech recognition.",
        eligibility="PhD in Computer Science or related field.", deadline=date(2026, 12, 20),
        status="open", url="https://euraxess.ec.europa.eu/jobs/000001", source="euraxess", group_ids=[404],
    ),
    Opportunity(
        id=3, type="scholarship", title="Beca de introducción a la investigación en bioinformática",
        organization="Universitat de València", level="grado", location="Valencia",
        description="Colaboración de 6 meses en análisis de datos genómicos.",
        eligibility="Estudiantes de último curso de grado.", deadline=date(2027, 2, 28),
        status="upcoming", url="https://www.uv.es/becas/intro-investigacion", source="uv", group_ids=[202],
    ),
    Opportunity(
        id=4, type="grant", title="Proyectos de Generación de Conocimiento 2025",
        organization="Agencia Estatal de Investigación", level="investigador", location="España",
        description="Ayudas a proyectos de investigación no orientada.", deadline=date(2026, 3, 1),
        status="closed", url="https://www.aei.gob.es/convocatorias/pgc-2025", source="bdns", group_ids=[101],
    ),
]  # fmt: skip


def _norm(text: str) -> str:
    return "".join(c for c in unicodedata.normalize("NFKD", text.casefold()) if not unicodedata.combining(c))


@router.get("/opportunities", response_model=OpportunitiesResponse)
def list_opportunities(
    group_id: int | None = Query(default=None, description="Solo oportunidades relacionadas con este grupo"),
    q: str | None = Query(default=None, max_length=200, description="Texto libre"),
) -> OpportunitiesResponse:
    """Oportunidades (doctorado, postdoc, becas, ayudas…) filtradas por grupo y/o texto (STUB)."""
    items = OPPORTUNITIES
    if group_id is not None:
        items = [
            o.model_copy(update={"score": _SCORES.get((o.id, group_id))}) for o in items if group_id in o.group_ids
        ]
        items.sort(key=lambda o: o.score or 0, reverse=True)
    if q and q.strip():
        needle = _norm(q.strip())
        items = [o for o in items if needle in _norm(f"{o.title} {o.organization or ''} {o.description or ''}")]
    return OpportunitiesResponse(total=len(items), items=items)
