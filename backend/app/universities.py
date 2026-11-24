"""/universities y /universities/{code}/stats (contrato SCRUM-99, datos reales SCRUM-111).

Consultas sobre las vistas y funciones de `db/stats.sql`. Solo cuentan grupos activos y no duplicados.
"""

from __future__ import annotations

from fastapi import APIRouter, HTTPException, Request
from pydantic import BaseModel, Field

from .db import DatabaseUnavailable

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


class Coverage(BaseModel):
    """SCRUM-140: qué parte de lo catalogado tiene cada tipo de dato (para avisos honestos)."""

    groups_with_researchers: int = Field(ge=0)
    groups_with_publications: int = Field(ge=0)
    researchers_with_publications: int = Field(ge=0, description="Investigadores con match en OpenAlex")
    capabilities: int = Field(ge=0, description="Capacidades, servicios y tecnologías de sus grupos")
    opportunity_links: int = Field(ge=0, description="Vínculos grupo-oportunidad (opportunity_group)")


class YearCount(BaseModel):
    year: int
    count: int = Field(ge=0)


class UniversityStats(BaseModel):
    code: str
    name: str
    kpis: Kpis
    top_areas: list[Count]
    sdg: list[SdgCount]
    cities: list[Count]
    group_types: list[Count]
    coverage: Coverage | None = None
    publications_by_year: list[YearCount] = Field(default_factory=list)
    notes: list[str] = Field(default_factory=list, description="Limitaciones conocidas de los datos")


TOP_AREAS = 8

ACTIVE = "g.active AND g.duplicate_of IS NULL"

# SCRUM-140: avisos honestos de cobertura por universidad (docs/fuentes).
UNIVERSITY_NOTES: dict[str, str] = {
    "UGR": "La Universidad de Granada no publica los miembros de sus grupos: no hay investigadores ni publicaciones "
    "vinculadas.",
    "UPV": "De la UPV solo se conocen los responsables de proyecto publicados en su portal (no la plantilla completa) "
    "y sus publicaciones se limitan a las de esas personas.",
    "UPM": "La UPM publica pocos miembros por grupo: la cobertura de investigadores y publicaciones es parcial.",
}
OPENALEX_NOTE = (
    "Publicaciones de OpenAlex enlazadas por nombre y ORCID de los investigadores: cerca de la mitad (≈49 %) tiene "
    "coincidencia, así que el recuento es un mínimo."
)


def get_pool(request: Request):
    pool = request.app.state.pool
    if pool is None:
        raise DatabaseUnavailable("DATABASE_URL no configurada")
    return pool


def _counts(rows) -> list[Count]:
    return [Count(label=r["label"], count=r["count"]) for r in rows]


def fetch_universities(conn, codes: list[str] | None = None) -> list[University]:
    rows = conn.execute(
        """
        SELECT u.code, u.name, u.short_name, u.city, u.region, u.website, u.ror_id, u.latitude, u.longitude,
               u.image_url, u.image_credit, u.logo_url, s.groups
        FROM university u JOIN gpr_university_stats s ON s.university_id = u.id
        WHERE %(codes)s::text[] IS NULL OR u.code = ANY(%(codes)s::text[])
        ORDER BY s.groups DESC, u.code
        """,
        {"codes": codes},
    ).fetchall()
    return [University(**r) for r in rows]


def group_breakdowns(conn, group_ids: list[int], by_line_category: bool) -> tuple[list[Count], list[SdgCount]]:
    """Áreas principales y ODS de un conjunto de grupos.

    Universidad: grupos por `area`. Grupo: líneas por `category` (o el área del grupo si falta)."""
    if by_line_category:
        areas = conn.execute(
            """
            SELECT coalesce(nullif(l.category, ''), g.area) AS label, count(*) AS count
            FROM research_line l JOIN research_group g ON g.id = l.group_id
            WHERE l.group_id = ANY(%s) AND coalesce(nullif(l.category, ''), g.area) IS NOT NULL
            GROUP BY 1 ORDER BY 2 DESC, 1 LIMIT %s
            """,
            (group_ids, TOP_AREAS),
        ).fetchall()
    else:
        areas = conn.execute(
            """
            SELECT g.area AS label, count(*) AS count FROM research_group g
            WHERE g.id = ANY(%s) AND nullif(g.area, '') IS NOT NULL
            GROUP BY 1 ORDER BY 2 DESC, 1 LIMIT %s
            """,
            (group_ids, TOP_AREAS),
        ).fetchall()
    sdg = conn.execute("SELECT sdg, count FROM gpr_sdg_counts(%s)", (group_ids,)).fetchall()
    return _counts(areas), [SdgCount(sdg=r["sdg"], count=r["count"]) for r in sdg]


def fetch_stats(conn, code: str) -> UniversityStats:
    row = conn.execute(
        """
        SELECT u.id, u.code, u.name, u.city, s.groups, s.lines, s.researchers, s.publications, s.projects
        FROM university u JOIN gpr_university_stats s ON s.university_id = u.id
        WHERE u.code = upper(%s)
        """,
        (code,),
    ).fetchone()
    if row is None:
        raise HTTPException(status_code=404, detail=f"Universidad {code!r} no encontrada")
    group_ids = [
        r["id"]
        for r in conn.execute(
            f"SELECT g.id FROM research_group g WHERE g.university_id = %s AND {ACTIVE}", (row["id"],)
        )
    ]
    top_areas, sdg = group_breakdowns(conn, group_ids, by_line_category=False)
    group_types = conn.execute(
        f"""
        SELECT g.group_type AS label, count(*) AS count FROM research_group g
        WHERE g.university_id = %s AND {ACTIVE} GROUP BY 1 ORDER BY 2 DESC, 1
        """,
        (row["id"],),
    ).fetchall()
    cov = conn.execute(
        """
        SELECT
          (SELECT count(DISTINCT gr.group_id) FROM group_researcher gr WHERE gr.group_id = ANY(%(ids)s)) AS gwr,
          (SELECT count(DISTINCT gp.group_id) FROM group_publication gp WHERE gp.group_id = ANY(%(ids)s)) AS gwp,
          (SELECT count(DISTINCT gr.researcher_id) FROM group_researcher gr
            WHERE gr.group_id = ANY(%(ids)s)
              AND EXISTS (SELECT 1 FROM researcher_publication rp WHERE rp.researcher_id = gr.researcher_id)) AS rwp,
          (SELECT count(*) FROM capability c WHERE c.group_id = ANY(%(ids)s)) AS caps,
          (SELECT count(*) FROM opportunity_group og WHERE og.group_id = ANY(%(ids)s)) AS opps
        """,
        {"ids": group_ids},
    ).fetchone()
    by_year = conn.execute(
        """
        SELECT p.year, count(DISTINCT p.id) AS count FROM group_publication gp
        JOIN publication p ON p.id = gp.publication_id
        WHERE gp.group_id = ANY(%s) AND p.year BETWEEN 1990 AND extract(year FROM now())::int
        GROUP BY 1 ORDER BY 1
        """,
        (group_ids,),
    ).fetchall()
    coverage = Coverage(
        groups_with_researchers=cov["gwr"],
        groups_with_publications=cov["gwp"],
        researchers_with_publications=cov["rwp"],
        capabilities=cov["caps"],
        opportunity_links=cov["opps"],
    )
    # Los grupos no tienen campus propio: se asignan a la ciudad de su universidad.
    cities = [Count(label=row["city"], count=row["groups"])] if row["groups"] else []
    return UniversityStats(
        code=row["code"],
        name=row["name"],
        kpis=Kpis(**{k: row[k] for k in ("groups", "lines", "researchers", "publications", "projects")}),
        top_areas=top_areas,
        sdg=sdg,
        cities=cities,
        group_types=_counts(group_types),
        coverage=coverage,
        publications_by_year=[YearCount(**r) for r in by_year],
        notes=university_notes(row["code"], row["researchers"], coverage),
    )


def university_notes(code: str, researchers: int, cov: Coverage) -> list[str]:
    """Avisos honestos de cobertura (SCRUM-140)."""
    notes = [UNIVERSITY_NOTES[code.upper()]] if code.upper() in UNIVERSITY_NOTES else []
    if researchers and cov.researchers_with_publications:
        pct = round(100 * cov.researchers_with_publications / researchers)
        notes.append(
            f"{pct} % de sus investigadores tiene publicaciones enlazadas en OpenAlex (por nombre y ORCID); el resto "
            "no se ha podido identificar con seguridad."
        )
    elif researchers and not cov.groups_with_publications and code.upper() not in UNIVERSITY_NOTES:
        notes.append(OPENALEX_NOTE)
    return notes


@router.get("/universities", response_model=list[University])
def list_universities(request: Request) -> list[University]:
    """Universidades con datos cargados, de más a menos grupos activos."""
    with get_pool(request).connection() as conn:
        return fetch_universities(conn)


@router.get("/universities/{code}/stats", response_model=UniversityStats)
def university_stats(code: str, request: Request) -> UniversityStats:
    """KPIs y distribuciones de una universidad (404 si no existe)."""
    with get_pool(request).connection() as conn:
        return fetch_stats(conn, code)


# --- Unidades organizativas (SCRUM-136) --------------------------------------------------------------------------
class OrgUnit(BaseModel):
    id: int
    name: str
    type: str = Field(description="faculty, school, department, institute, centre u other")
    parent_unit_id: int | None = None
    groups: int = Field(ge=0, description="Grupos activos y no duplicados asignados directamente a la unidad")


@router.get("/universities/{code}/units", response_model=list[OrgUnit])
def university_units(code: str, request: Request) -> list[OrgUnit]:
    """Unidades organizativas de una universidad (facultades, escuelas, departamentos, institutos…) con su nº de
    grupos y su unidad padre. Lista vacía si aún no se han cargado; 404 si la universidad no existe."""
    with get_pool(request).connection() as conn:
        uni = conn.execute("SELECT id FROM university WHERE code = upper(%s)", (code,)).fetchone()
        if uni is None:
            raise HTTPException(status_code=404, detail=f"Universidad {code!r} no encontrada")
        rows = conn.execute(
            f"""
            SELECT ou.id, ou.name, ou.type, ou.parent_unit_id,
                   (SELECT count(*) FROM research_group g WHERE g.unit_id = ou.id AND {ACTIVE}) AS groups
            FROM organizational_unit ou WHERE ou.university_id = %s ORDER BY ou.name, ou.id
            """,
            (uni["id"],),
        ).fetchall()
    return [OrgUnit(**r) for r in rows]
