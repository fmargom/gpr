"""Contrato de /universities (SCRUM-99): STUB con datos fijos realistas.

Fija la forma de la respuesta para que el frontend trabaje en paralelo. La implementación real
(consultas a university, research_group, project, publication…) la sustituye sin cambiar los modelos.
"""

from __future__ import annotations

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

router = APIRouter(tags=["universities"])


class University(BaseModel):
    code: str = Field(examples=["UPV"])
    name: str
    short_name: str | None = None
    city: str
    region: str | None = None
    website: str | None = None
    ror_id: str | None = None
    latitude: float | None = None
    longitude: float | None = None
    image_url: str | None = None
    image_credit: str | None = None
    logo_url: str | None = None
    groups: int = Field(ge=0, description="Grupos/estructuras activos")


class Kpis(BaseModel):
    groups: int = Field(ge=0)
    lines: int = Field(ge=0)
    researchers: int = Field(ge=0)
    publications: int = Field(ge=0)
    projects: int = Field(ge=0)


class Count(BaseModel):
    """Par etiqueta/recuento para gráficos (áreas, ciudades, tipos de grupo)."""

    label: str
    count: int = Field(ge=0)


class SdgCount(BaseModel):
    sdg: int = Field(ge=1, le=17)
    count: int = Field(ge=0)


class UniversityStats(BaseModel):
    code: str
    name: str
    kpis: Kpis
    top_areas: list[Count]
    sdg: list[SdgCount]
    cities: list[Count]
    group_types: list[Count]


UNIVERSITIES: dict[str, University] = {
    "UPV": University(
        code="UPV", name="Universitat Politècnica de València", short_name="UPV", city="Valencia",
        region="Comunitat Valenciana", website="https://www.upv.es", ror_id="https://ror.org/01460j859",
        latitude=39.4816, longitude=-0.3436, groups=67,
    ),
    "UV": University(
        code="UV", name="Universitat de València", short_name="UV", city="Valencia",
        region="Comunitat Valenciana", website="https://www.uv.es", ror_id="https://ror.org/043nxc105",
        latitude=39.4783, longitude=-0.3619, groups=451,
    ),
    "UC3M": University(
        code="UC3M", name="Universidad Carlos III de Madrid", short_name="UC3M", city="Madrid",
        region="Comunidad de Madrid", website="https://www.uc3m.es", ror_id="https://ror.org/03ths8210",
        latitude=40.3166, longitude=-3.7266, groups=136,
    ),
}  # fmt: skip

STATS: dict[str, UniversityStats] = {
    "UPV": UniversityStats(
        code="UPV", name=UNIVERSITIES["UPV"].name,
        kpis=Kpis(groups=67, lines=1121, researchers=1890, publications=4210, projects=312),
        top_areas=[Count(label="Ingeniería", count=24), Count(label="Tecnologías de la información", count=15),
                   Count(label="Ciencias de la vida", count=9), Count(label="Arquitectura", count=7)],
        sdg=[SdgCount(sdg=9, count=310), SdgCount(sdg=7, count=142), SdgCount(sdg=6, count=98),
             SdgCount(sdg=11, count=87)],
        cities=[Count(label="Valencia", count=58), Count(label="Alcoy", count=5), Count(label="Gandia", count=4)],
        group_types=[Count(label="institute", count=41), Count(label="centre", count=14),
                     Count(label="department", count=12)],
    ),
    "UV": UniversityStats(
        code="UV", name=UNIVERSITIES["UV"].name,
        kpis=Kpis(groups=451, lines=1573, researchers=1702, publications=5120, projects=268),
        top_areas=[Count(label="Ciencias de la salud", count=96), Count(label="Ciencias sociales", count=88),
                   Count(label="Humanidades", count=74), Count(label="Ciencias experimentales", count=69)],
        sdg=[SdgCount(sdg=3, count=401), SdgCount(sdg=4, count=176), SdgCount(sdg=16, count=121),
             SdgCount(sdg=10, count=95)],
        cities=[Count(label="Valencia", count=430), Count(label="Burjassot", count=21)],
        group_types=[Count(label="group", count=451)],
    ),
    "UC3M": UniversityStats(
        code="UC3M", name=UNIVERSITIES["UC3M"].name,
        kpis=Kpis(groups=136, lines=1086, researchers=942, publications=2870, projects=190),
        top_areas=[Count(label="Ingeniería", count=41), Count(label="Ciencias sociales y jurídicas", count=38),
                   Count(label="Economía", count=22), Count(label="Humanidades", count=12)],
        sdg=[SdgCount(sdg=9, count=188), SdgCount(sdg=8, count=133), SdgCount(sdg=16, count=97),
             SdgCount(sdg=7, count=61)],
        cities=[Count(label="Getafe", count=71), Count(label="Leganés", count=52),
                Count(label="Colmenarejo", count=13)],
        group_types=[Count(label="group", count=136)],
    ),
}  # fmt: skip


def get_university(code: str) -> University:
    uni = UNIVERSITIES.get(code.upper())
    if uni is None:
        raise HTTPException(status_code=404, detail=f"Universidad {code!r} no encontrada")
    return uni


@router.get("/universities", response_model=list[University])
def list_universities() -> list[University]:
    """Universidades con datos cargados (STUB)."""
    return list(UNIVERSITIES.values())


@router.get("/universities/{code}/stats", response_model=UniversityStats)
def university_stats(code: str) -> UniversityStats:
    """KPIs y distribuciones de una universidad (STUB)."""
    get_university(code)
    return STATS[code.upper()]
