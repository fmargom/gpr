"""/compare (contrato SCRUM-99, datos reales SCRUM-111).

`GET /compare?ids=UPV,UV` compara universidades (códigos) y `GET /compare?ids=12,34` compara grupos (ids
numéricos). Entre 2 y 4 elementos, todos del mismo tipo.
"""

from __future__ import annotations

from typing import Literal

from fastapi import APIRouter, HTTPException, Query, Request
from pydantic import BaseModel, Field

from .universities import Count, Kpis, SdgCount, fetch_stats, get_pool, group_breakdowns

router = APIRouter(tags=["compare"])


class GroupKpis(BaseModel):
    lines: int = Field(ge=0)
    researchers: int = Field(ge=0)
    publications: int = Field(ge=0)
    projects: int = Field(ge=0)


class CompareItem(BaseModel):
    id: str = Field(description="Código de universidad o id de grupo (como texto)")
    name: str
    university_code: str
    city: str
    kpis: Kpis | GroupKpis
    top_areas: list[Count] = Field(default_factory=list)
    sdg: list[SdgCount] = Field(default_factory=list)


class CompareResponse(BaseModel):
    kind: Literal["university", "group"]
    items: list[CompareItem]


def _group_items(conn, ids: list[int]) -> list[CompareItem]:
    rows = conn.execute(
        """
        SELECT g.id, g.name, u.code AS university_code, u.city,
               s.lines, s.researchers, s.publications, s.projects
        FROM gpr_group_stats s
        JOIN research_group g ON g.id = s.group_id
        JOIN university u ON u.id = g.university_id
        WHERE g.id = ANY(%s)
        """,
        (ids,),
    ).fetchall()
    by_id = {r["id"]: r for r in rows}
    missing = [str(i) for i in ids if i not in by_id]
    if missing:
        raise HTTPException(status_code=404, detail=f"Grupos no encontrados: {', '.join(missing)}")
    items = []
    for i in ids:
        r = by_id[i]
        top_areas, sdg = group_breakdowns(conn, [i], by_line_category=True)
        items.append(
            CompareItem(
                id=str(i),
                name=r["name"],
                university_code=r["university_code"],
                city=r["city"],
                kpis=GroupKpis(**{k: r[k] for k in ("lines", "researchers", "publications", "projects")}),
                top_areas=top_areas,
                sdg=sdg,
            )
        )
    return items


def _university_items(conn, codes: list[str]) -> list[CompareItem]:
    city = {r["code"]: r["city"] for r in conn.execute("SELECT code, city FROM university")}
    items = []
    for code in codes:
        st = fetch_stats(conn, code)
        items.append(
            CompareItem(
                id=st.code, name=st.name, university_code=st.code, city=city[st.code], kpis=st.kpis,
                top_areas=st.top_areas, sdg=st.sdg,
            )
        )  # fmt: skip
    return items


@router.get("/compare", response_model=CompareResponse)
def compare(
    request: Request,
    ids: str = Query(description="2-4 códigos de universidad o ids de grupo, separados por comas"),
):
    """Compara 2-4 universidades o grupos (activos)."""
    parts = list(dict.fromkeys(p.strip().upper() for p in ids.split(",") if p.strip()))
    if not 2 <= len(parts) <= 4:
        raise HTTPException(status_code=422, detail="Indica entre 2 y 4 ids distintos")
    numeric = [p.isdigit() for p in parts]
    if any(numeric) and not all(numeric):
        raise HTTPException(status_code=422, detail="No se pueden mezclar universidades y grupos")
    with get_pool(request).connection() as conn:
        if all(numeric):
            return CompareResponse(kind="group", items=_group_items(conn, [int(p) for p in parts]))
        return CompareResponse(kind="university", items=_university_items(conn, parts))
