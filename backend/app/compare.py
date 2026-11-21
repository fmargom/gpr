"""Contrato de /compare (SCRUM-99): STUB con datos fijos realistas.

`GET /compare?ids=UPV,UV` compara universidades (códigos) y `GET /compare?ids=12,34` compara grupos (ids
numéricos). Entre 2 y 4 elementos, todos del mismo tipo.
"""

from __future__ import annotations

from typing import Literal

from fastapi import APIRouter, HTTPException, Query
from pydantic import BaseModel, Field

from .universities import STATS, Count, Kpis, SdgCount, get_university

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


GROUPS: dict[int, CompareItem] = {
    101: CompareItem(
        id="101", name="Instituto Universitario de Investigación de Ingeniería del Agua y Medio Ambiente (IIAMA)",
        university_code="UPV", city="Valencia",
        kpis=GroupKpis(lines=18, researchers=64, publications=212, projects=23),
        top_areas=[Count(label="Recursos hídricos", count=9), Count(label="Medio ambiente", count=6)],
        sdg=[SdgCount(sdg=6, count=12), SdgCount(sdg=13, count=5)],
    ),
    202: CompareItem(
        id="202", name="Grup d'Investigació en Bioinformàtica i Genòmica", university_code="UV", city="Valencia",
        kpis=GroupKpis(lines=6, researchers=11, publications=48, projects=4),
        top_areas=[Count(label="Bioinformática", count=4), Count(label="Genómica", count=2)],
        sdg=[SdgCount(sdg=3, count=5)],
    ),
    303: CompareItem(
        id="303", name="Polymer Composites Group", university_code="UC3M", city="Leganés",
        kpis=GroupKpis(lines=5, researchers=9, publications=37, projects=6),
        top_areas=[Count(label="Ciencia de materiales", count=5)],
        sdg=[SdgCount(sdg=9, count=4), SdgCount(sdg=12, count=1)],
    ),
    404: CompareItem(
        id="404", name="Pattern Recognition and Human Language Technology (PRHLT)", university_code="UPV",
        city="Valencia",
        kpis=GroupKpis(lines=12, researchers=38, publications=165, projects=17),
        top_areas=[Count(label="Inteligencia artificial", count=8), Count(label="Lingüística computacional", count=4)],
        sdg=[SdgCount(sdg=9, count=9), SdgCount(sdg=4, count=3)],
    ),
}  # fmt: skip


def _university_item(code: str) -> CompareItem:
    uni = get_university(code)
    st = STATS[uni.code]
    return CompareItem(
        id=uni.code, name=uni.name, university_code=uni.code, city=uni.city, kpis=st.kpis,
        top_areas=st.top_areas, sdg=st.sdg,
    )  # fmt: skip


@router.get("/compare", response_model=CompareResponse)
def compare(ids: str = Query(description="2-4 códigos de universidad o ids de grupo, separados por comas")):
    """Compara 2-4 universidades o grupos (STUB)."""
    parts = list(dict.fromkeys(p.strip() for p in ids.split(",") if p.strip()))
    if not 2 <= len(parts) <= 4:
        raise HTTPException(status_code=422, detail="Indica entre 2 y 4 ids distintos")
    numeric = [p.isdigit() for p in parts]
    if all(numeric):
        missing = [p for p in parts if int(p) not in GROUPS]
        if missing:
            raise HTTPException(status_code=404, detail=f"Grupos no encontrados: {', '.join(missing)}")
        return CompareResponse(kind="group", items=[GROUPS[int(p)] for p in parts])
    if any(numeric):
        raise HTTPException(status_code=422, detail="No se pueden mezclar universidades y grupos")
    return CompareResponse(kind="university", items=[_university_item(p) for p in parts])
