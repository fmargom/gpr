"""/groups, /groups/{id} y /research-lines (SCRUM-127).

Lectura de grupos y líneas desde la API propia (antes solo había lectura directa de Supabase). Por defecto solo
grupos activos (`active`, SCRUM-126) y nunca duplicados (`duplicate_of`, SCRUM-39). Los filtros se comparten con
/search (`filter_sql`) y los recuentos por grupo con el explorador (`group_summaries`).
"""

from __future__ import annotations

from datetime import datetime
from typing import Annotated, Literal

from fastapi import APIRouter, HTTPException, Query, Request
from pydantic import BaseModel, Field

from .sdg import SDG_NAMES
from .universities import OPENALEX_NOTE, UNIVERSITY_NOTES, get_pool

router = APIRouter(tags=["groups"])

GroupTypeQ = Literal["group", "institute", "department", "centre", "other"]
ActiveQ = Literal["true", "false", "all"]
Sdg = Annotated[int, Field(ge=1, le=17)]

# Aviso de precisión de los vínculos grupo-proyecto de CORDIS (docs/fuentes/cordis.md).
CORDIS_NOTE = (
    "Proyectos vinculados automáticamente desde CORDIS por la participación de la universidad y la afinidad "
    "temática: la asociación acierta en torno al 73 % de los casos. Compruébalo en la fuente."
)
RECENT_PUBLICATIONS = 10
MAX_PROJECTS = 20
MAX_TOPICS = 12
MAX_CAPABILITIES = 40


def filter_sql(
    *,
    universities: list[str] | None = None,
    cities: list[str] | None = None,
    group_types: list[str] | None = None,
    areas: list[str] | None = None,
    sdgs: list[int] | None = None,
    active: bool | None = None,
    unit_ids: list[int] | None = None,
) -> tuple[list[str], dict]:
    """Condiciones SQL (sobre `g` = research_group y `u` = university) y sus parámetros."""
    where: list[str] = []
    params: dict = {}
    if universities:
        where.append("upper(u.code) = ANY(%(f_universities)s::text[])")
        params["f_universities"] = [x.strip().upper() for x in universities]
    if cities:
        where.append("lower(f_unaccent(u.city)) = ANY(SELECT lower(f_unaccent(x)) FROM unnest(%(f_cities)s::text[]) x)")
        params["f_cities"] = [x.strip() for x in cities]
    if group_types:
        where.append("g.group_type = ANY(%(f_group_types)s::text[])")
        params["f_group_types"] = list(group_types)
    if areas:
        where.append("lower(f_unaccent(g.area)) = ANY(SELECT lower(f_unaccent(x)) FROM unnest(%(f_areas)s::text[]) x)")
        params["f_areas"] = [x.strip() for x in areas]
    if sdgs:
        where.append(
            "EXISTS (SELECT 1 FROM research_line fl WHERE fl.group_id = g.id AND fl.sdg && %(f_sdgs)s::smallint[])"
        )
        params["f_sdgs"] = sorted(set(sdgs))
    if active is not None:
        where.append("g.active = %(f_active)s")
        params["f_active"] = active
    if unit_ids:
        where.append("g.unit_id = ANY(%(f_unit_ids)s::bigint[])")
        params["f_unit_ids"] = sorted(set(unit_ids))
    return where, params


def _active(value: ActiveQ) -> bool | None:
    return None if value == "all" else value == "true"


# Recuentos y ODS dominante de un grupo (subconsultas correlacionadas sobre `g`).
COUNTS_SQL = """
    (SELECT count(*) FROM research_line l WHERE l.group_id = g.id) AS n_lines,
    (SELECT count(*) FROM group_researcher gr JOIN researcher r ON r.id = gr.researcher_id
      WHERE gr.group_id = g.id AND r.duplicate_of IS NULL) AS n_researchers,
    (SELECT count(*) FROM group_publication gp WHERE gp.group_id = g.id) AS n_publications,
    (SELECT count(*) FROM group_project gj WHERE gj.group_id = g.id) AS n_projects,
    (SELECT s FROM research_line l, unnest(l.sdg) s WHERE l.group_id = g.id
      GROUP BY s ORDER BY count(*) DESC, s LIMIT 1) AS dominant_sdg,
    coalesce((SELECT array_agg(DISTINCT s ORDER BY s) FROM research_line l, unnest(l.sdg) s
               WHERE l.group_id = g.id), '{}') AS sdgs
"""


class GroupCounts(BaseModel):
    n_lines: int = Field(ge=0)
    n_researchers: int = Field(ge=0)
    n_publications: int = Field(ge=0)
    n_projects: int = Field(ge=0)
    dominant_sdg: int | None = Field(default=None, description="ODS más frecuente entre sus líneas")
    sdgs: list[int] = Field(default_factory=list, description="ODS distintos de sus líneas")


class GroupSummary(GroupCounts):
    id: int
    name: str
    acronym: str | None = None
    group_type: str
    area: str | None = None
    active: bool
    university_code: str
    university_name: str
    city: str
    official_url: str
    retrieved_at: datetime


class GroupsResponse(BaseModel):
    total: int
    limit: int
    offset: int
    items: list[GroupSummary]


def group_summaries(conn, ids: list[int]) -> dict[int, dict]:
    """Área, vigencia, unidad (y su padre), recuentos y ODS de varios grupos (enriquecimiento de /search)."""
    if not ids:
        return {}
    rows = conn.execute(
        f"""SELECT g.id, g.area, g.active, g.unit_id, ou.name AS unit_name, pu.name AS parent_unit_name, {COUNTS_SQL}
            FROM research_group g
            LEFT JOIN organizational_unit ou ON ou.id = g.unit_id
            LEFT JOIN organizational_unit pu ON pu.id = ou.parent_unit_id
            WHERE g.id = ANY(%s::bigint[])""",
        (ids,),
    ).fetchall()
    return {r["id"]: {k: v for k, v in r.items() if k != "id"} for r in rows}


def filter_ids(conn, ids: list[int], where: list[str], params: dict) -> set[int]:
    """Subconjunto de `ids` que cumple las condiciones de `filter_sql`."""
    if not ids:
        return set()
    sql = (
        "SELECT g.id FROM research_group g JOIN university u ON u.id = g.university_id "
        f"WHERE g.id = ANY(%(f_ids)s::bigint[]) {''.join(' AND ' + w for w in where)}"
    )
    return {r["id"] for r in conn.execute(sql, params | {"f_ids": ids}).fetchall()}


def _like(text: str) -> str:
    return "%" + text.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_") + "%"


@router.get("/groups", response_model=GroupsResponse, summary="Listado de grupos con filtros")
def list_groups(
    request: Request,
    q: str | None = Query(default=None, max_length=200, description="Texto en nombre o acrónimo"),
    university: Annotated[list[str] | None, Query(description="Código de universidad (UPV, UV…)")] = None,
    city: Annotated[list[str] | None, Query(description="Ciudad")] = None,
    group_type: Annotated[list[GroupTypeQ] | None, Query(description="Tipo de entidad")] = None,
    area: Annotated[list[str] | None, Query(description="Área temática (exacta, sin distinguir acentos)")] = None,
    sdg: Annotated[list[Sdg] | None, Query(description="ODS de alguna de sus líneas")] = None,
    unit_id: int | None = Query(default=None, description="Unidad organizativa (organizational_unit.id)"),
    active: Annotated[ActiveQ, Query(description="true (por defecto), false o all")] = "true",
    order: Literal["name", "activity"] = Query(default="name", description="Por nombre o por actividad"),
    limit: int = Query(default=20, ge=1, le=100),
    offset: int = Query(default=0, ge=0, le=100_000),
) -> GroupsResponse:
    """Grupos no duplicados, paginados, con recuentos de líneas, investigadores, publicaciones y proyectos y el ODS
    dominante. `order=activity`: más publicaciones + 3 × proyectos primero."""
    where, params = filter_sql(
        universities=university, cities=city, group_types=group_type, areas=area, sdgs=sdg, active=_active(active)
    )
    where.insert(0, "g.duplicate_of IS NULL")
    if unit_id is not None:
        where.append("g.unit_id = %(unit_id)s")
        params["unit_id"] = unit_id
    if q and q.strip():
        where.append("f_unaccent(concat_ws(' ', g.name, g.acronym)) ILIKE f_unaccent(%(q)s)")
        params["q"] = _like(" ".join(q.split()))
    order_sql = "x.name, x.id" if order == "name" else "(x.n_publications + 3 * x.n_projects) DESC, x.name, x.id"
    sql = f"""
        WITH base AS (
            SELECT g.id FROM research_group g JOIN university u ON u.id = g.university_id
            WHERE {" AND ".join(where)}
        ), x AS (
            SELECT g.id, g.name, g.acronym, g.group_type, g.area, g.active, u.code AS university_code,
                   u.name AS university_name, u.city, g.official_url, g.retrieved_at, {COUNTS_SQL}
            FROM research_group g JOIN university u ON u.id = g.university_id
            WHERE g.id IN (SELECT id FROM base)
        )
        SELECT x.*, count(*) OVER () AS total FROM x ORDER BY {order_sql} LIMIT %(limit)s OFFSET %(offset)s"""
    params |= {"limit": limit, "offset": offset}
    with get_pool(request).connection() as conn:
        rows = conn.execute(sql, params).fetchall()
        if rows:
            total = rows[0]["total"]
        else:
            total = conn.execute(
                "SELECT count(*) AS n FROM research_group g JOIN university u ON u.id = g.university_id "
                f"WHERE {' AND '.join(where)}",
                params,
            ).fetchone()["n"]
    return GroupsResponse(
        total=total,
        limit=limit,
        offset=offset,
        items=[GroupSummary(**{k: v for k, v in r.items() if k != "total"}) for r in rows],
    )


# --- Detalle ----------------------------------------------------------------------------------------------------
class ParentUnitRef(BaseModel):
    id: int
    name: str
    type: str


class UnitRef(BaseModel):
    id: int
    name: str
    type: str
    parent_unit_id: int | None = None
    parent: ParentUnitRef | None = Field(default=None, description="Unidad de la que depende (si se conoce)")


class UniversityRef(BaseModel):
    code: str
    name: str
    short_name: str | None = None
    city: str
    website: str | None = None


class LineOut(BaseModel):
    id: int
    name: str
    description: str | None = None
    category: str | None = None
    language: str | None = None
    sdg: list[int] = Field(default_factory=list)
    keywords: list[str] = Field(default_factory=list, description="Términos clave (TF-IDF, máx. 8)")


class ResearcherOut(BaseModel):
    id: int
    full_name: str
    role: Literal["director", "member", "collaborator", "unknown"]
    position: str | None = None
    orcid: str | None = None
    profile_url: str | None = None
    n_publications: int = Field(default=0, ge=0, description="Publicaciones OpenAlex enlazadas al investigador")


class YearCount(BaseModel):
    year: int
    count: int = Field(ge=0)


class TopicCount(BaseModel):
    name: str
    count: int = Field(ge=0)


class CapabilityOut(BaseModel):
    id: int
    name: str
    description: str | None = None
    kind: Literal["capability", "service", "technology", "infrastructure", "other"]
    source_url: str


class PublicationOut(BaseModel):
    id: int
    title: str
    year: int | None = None
    venue: str | None = None
    doi: str | None = None
    url: str | None = None
    cited_by_count: int = 0
    topics: list[str] = Field(default_factory=list, description="Temas OpenAlex")


class ProjectOut(BaseModel):
    id: int
    title: str
    acronym: str | None = None
    programme: str | None = None
    funder: str | None = None
    start_date: str | None = None
    end_date: str | None = None
    url: str | None = None
    source: str
    role: Literal["coordinator", "participant", "unknown"]


class SourceOut(BaseModel):
    name: str
    url: str
    retrieved_at: datetime | None = None


class SdgOut(BaseModel):
    sdg: int
    name: str
    lines: int


class GroupDetail(GroupCounts):
    id: int
    name: str
    acronym: str | None = None
    group_type: str
    description: str | None = None
    area: str | None = None
    parent_unit: str | None = None
    unit: UnitRef | None = Field(default=None, description="Unidad organizativa")
    website: str | None = None
    language: str | None = None
    official_url: str
    source_url: str
    retrieved_at: datetime
    active: bool
    duplicate_of: int | None = None
    university: UniversityRef
    lines: list[LineOut]
    researchers: list[ResearcherOut]
    publications: list[PublicationOut] = Field(description=f"Las {RECENT_PUBLICATIONS} más recientes")
    projects: list[ProjectOut]
    projects_note: str | None = Field(default=None, description="Aviso de precisión si hay proyectos de CORDIS")
    sdg_breakdown: list[SdgOut] = Field(default_factory=list)
    publications_by_year: list[YearCount] = Field(default_factory=list, description="Publicaciones por año")
    publication_topics: list[TopicCount] = Field(
        default_factory=list, description=f"Los {MAX_TOPICS} temas OpenAlex más frecuentes"
    )
    citations: int = Field(default=0, ge=0, description="Suma de citas de sus publicaciones")
    capabilities: list[CapabilityOut] = Field(default_factory=list, description="Capacidades, servicios, tecnologías")
    coverage_notes: list[str] = Field(default_factory=list, description="Limitaciones conocidas de los datos")
    sources: list[SourceOut]


@router.get("/groups/{group_id}", response_model=GroupDetail, summary="Ficha completa de un grupo")
def get_group(group_id: int, request: Request) -> GroupDetail:
    """Datos del grupo, líneas con ODS, investigadores con rol y ORCID, publicaciones recientes, proyectos
    relacionados (con aviso de precisión de CORDIS), fecha de recolección y fuentes. 404 si no existe."""
    with get_pool(request).connection() as conn:
        g = conn.execute(
            f"""
            SELECT g.id, g.name, g.acronym, g.group_type, g.description, g.area, g.parent_unit, g.website,
                   g.language, g.official_url, g.source_url, g.retrieved_at, g.active, g.duplicate_of, g.unit_id,
                   u.code, u.name AS u_name, u.short_name, u.city, u.website AS u_website, {COUNTS_SQL}
            FROM research_group g JOIN university u ON u.id = g.university_id WHERE g.id = %s
            """,
            (group_id,),
        ).fetchone()
        if g is None:
            raise HTTPException(status_code=404, detail=f"Grupo {group_id} no encontrado")
        unit = None
        if g["unit_id"] is not None:
            unit = conn.execute(
                """SELECT ou.id, ou.name, ou.type, ou.parent_unit_id,
                          pu.name AS p_name, pu.type AS p_type
                   FROM organizational_unit ou LEFT JOIN organizational_unit pu ON pu.id = ou.parent_unit_id
                   WHERE ou.id = %s""",
                (g["unit_id"],),
            ).fetchone()
        lines = conn.execute(
            "SELECT id, name, description, category, language, sdg, keywords FROM research_line WHERE group_id = %s "
            "ORDER BY name, id",
            (group_id,),
        ).fetchall()
        researchers = conn.execute(
            """
            SELECT r.id, r.full_name, gr.role, r.position, r.orcid, r.profile_url,
                   (SELECT count(*) FROM researcher_publication rp WHERE rp.researcher_id = r.id) AS n_publications
            FROM group_researcher gr JOIN researcher r ON r.id = gr.researcher_id
            WHERE gr.group_id = %s AND r.duplicate_of IS NULL
            ORDER BY CASE gr.role WHEN 'director' THEN 0 WHEN 'member' THEN 1 WHEN 'collaborator' THEN 2 ELSE 3 END,
                     r.full_name
            """,
            (group_id,),
        ).fetchall()
        publications = conn.execute(
            """
            SELECT p.id, p.title, p.year, p.venue, p.doi, p.url, p.cited_by_count, p.topics
            FROM group_publication gp JOIN publication p ON p.id = gp.publication_id
            WHERE gp.group_id = %s ORDER BY p.year DESC NULLS LAST, p.cited_by_count DESC, p.id LIMIT %s
            """,
            (group_id, RECENT_PUBLICATIONS),
        ).fetchall()
        by_year = conn.execute(
            """
            SELECT p.year, count(*) AS count FROM group_publication gp JOIN publication p ON p.id = gp.publication_id
            WHERE gp.group_id = %s AND p.year IS NOT NULL GROUP BY 1 ORDER BY 1
            """,
            (group_id,),
        ).fetchall()
        topics = conn.execute(
            """
            SELECT trim(t) AS name, count(*) AS count
            FROM group_publication gp JOIN publication p ON p.id = gp.publication_id,
                 unnest(string_to_array(p.topics, ';')) t
            WHERE gp.group_id = %s AND trim(t) <> '' GROUP BY 1 ORDER BY 2 DESC, 1 LIMIT %s
            """,
            (group_id, MAX_TOPICS),
        ).fetchall()
        citations = conn.execute(
            "SELECT coalesce(sum(p.cited_by_count), 0) AS n FROM group_publication gp "
            "JOIN publication p ON p.id = gp.publication_id WHERE gp.group_id = %s",
            (group_id,),
        ).fetchone()["n"]
        capabilities = conn.execute(
            """
            SELECT id, name, description, kind, source_url FROM capability WHERE group_id = %s
            ORDER BY CASE kind WHEN 'capability' THEN 0 WHEN 'service' THEN 1 WHEN 'technology' THEN 2 ELSE 3 END,
                     name, id
            LIMIT %s
            """,
            (group_id, MAX_CAPABILITIES),
        ).fetchall()
        projects = conn.execute(
            """
            SELECT p.id, p.title, p.acronym, p.programme, p.funder, p.start_date::text, p.end_date::text, p.url,
                   p.source, gj.role
            FROM group_project gj JOIN project p ON p.id = gj.project_id
            WHERE gj.group_id = %s ORDER BY p.start_date DESC NULLS LAST, p.id LIMIT %s
            """,
            (group_id, MAX_PROJECTS),
        ).fetchall()
        records = conn.execute(
            """
            SELECT source_name AS name, source_url AS url, max(retrieved_at) AS retrieved_at FROM source_record
            WHERE entity_type = 'research_group' AND entity_id = %s GROUP BY 1, 2 ORDER BY 1, 2
            """,
            (group_id,),
        ).fetchall()
    sdg_lines: dict[int, int] = {}
    for ln in lines:
        for s in ln["sdg"] or []:
            sdg_lines[s] = sdg_lines.get(s, 0) + 1
    sources = [SourceOut(name="Portal oficial", url=g["official_url"], retrieved_at=g["retrieved_at"])]
    if g["source_url"] != g["official_url"]:
        sources.append(SourceOut(name="Fuente de extracción", url=g["source_url"], retrieved_at=g["retrieved_at"]))
    seen = {s.url for s in sources}
    sources += [SourceOut(**r) for r in records if r["url"] not in seen]
    if publications and not any(s.name == "openalex" for s in sources):
        sources.append(SourceOut(name="openalex", url="https://openalex.org"))
    if any(p["source"] == "cordis" for p in projects) and not any(s.name == "cordis" for s in sources):
        sources.append(SourceOut(name="cordis", url="https://cordis.europa.eu"))
    return GroupDetail(
        **{k: g[k] for k in GroupDetail.model_fields if k in g},
        unit=UnitRef(
            id=unit["id"],
            name=unit["name"],
            type=unit["type"],
            parent_unit_id=unit["parent_unit_id"],
            parent=ParentUnitRef(id=unit["parent_unit_id"], name=unit["p_name"], type=unit["p_type"])
            if unit["p_name"] is not None
            else None,
        )
        if unit
        else None,
        university=UniversityRef(
            code=g["code"], name=g["u_name"], short_name=g["short_name"], city=g["city"], website=g["u_website"]
        ),
        lines=[LineOut(**{**r, "sdg": list(r["sdg"] or []), "keywords": list(r["keywords"] or [])}) for r in lines],
        researchers=[ResearcherOut(**r) for r in researchers],
        publications=[
            PublicationOut(**{**r, "topics": [t.strip() for t in (r["topics"] or "").split(";") if t.strip()]})
            for r in publications
        ],
        publications_by_year=[YearCount(**r) for r in by_year],
        publication_topics=[TopicCount(**r) for r in topics],
        citations=int(citations),
        capabilities=[CapabilityOut(**r) for r in capabilities],
        coverage_notes=coverage_notes(g["code"], g["n_researchers"], g["n_publications"]),
        projects=[ProjectOut(**r) for r in projects],
        projects_note=CORDIS_NOTE if any(p["source"] == "cordis" for p in projects) else None,
        sdg_breakdown=[
            SdgOut(sdg=s, name=SDG_NAMES.get(s, f"ODS {s}"), lines=n)
            for s, n in sorted(sdg_lines.items(), key=lambda kv: (-kv[1], kv[0]))
        ],
        sources=sources,
    )


def coverage_notes(code: str, n_researchers: int, n_publications: int) -> list[str]:
    """Avisos de limitación de los datos de un grupo (universidad, investigadores, publicaciones)."""
    notes: list[str] = []
    if code.upper() in UNIVERSITY_NOTES:
        notes.append(UNIVERSITY_NOTES[code.upper()])
    if n_researchers and n_publications:
        notes.append(OPENALEX_NOTE)
    elif n_researchers and not n_publications and code.upper() not in UNIVERSITY_NOTES:
        notes.append("Ninguno de sus investigadores tiene publicaciones enlazadas en OpenAlex todavía.")
    return notes


# --- Líneas -----------------------------------------------------------------------------------------------------
class LineGroupRef(BaseModel):
    id: int
    name: str
    acronym: str | None = None
    group_type: str
    university_code: str
    city: str


class LineItem(LineOut):
    group: LineGroupRef


class LinesResponse(BaseModel):
    total: int
    limit: int
    offset: int
    items: list[LineItem]


@router.get("/research-lines", response_model=LinesResponse, summary="Búsqueda y listado de líneas")
def list_lines(
    request: Request,
    q: str | None = Query(default=None, max_length=200, description="Palabras en nombre, categoría o descripción"),
    university: Annotated[list[str] | None, Query()] = None,
    city: Annotated[list[str] | None, Query()] = None,
    group_type: Annotated[list[GroupTypeQ] | None, Query()] = None,
    area: Annotated[list[str] | None, Query(description="Área del grupo")] = None,
    sdg: Annotated[list[Sdg] | None, Query(description="ODS de la línea")] = None,
    group_id: int | None = Query(default=None, description="Solo las líneas de este grupo"),
    active: Annotated[ActiveQ, Query(description="Vigencia del grupo: true (por defecto), false o all")] = "true",
    limit: int = Query(default=20, ge=1, le=100),
    offset: int = Query(default=0, ge=0, le=100_000),
) -> LinesResponse:
    """Líneas de grupos no duplicados. Con `q`, ordenadas por relevancia (mismo analizador que /search); sin `q`,
    por nombre."""
    where, params = filter_sql(
        universities=university, cities=city, group_types=group_type, areas=area, active=_active(active)
    )
    where.insert(0, "g.duplicate_of IS NULL")
    if sdg:
        where.append("l.sdg && %(l_sdgs)s::smallint[]")
        params["l_sdgs"] = sorted(set(sdg))
    if group_id is not None:
        where.append("l.group_id = %(group_id)s")
        params["group_id"] = group_id
    order = "l.name, l.id"
    if q and q.strip():
        # SCRUM-136: también casan las keywords (keywords_tsv, peso B)
        where.append("(l.search_tsv @@ gpr_tsquery(%(q)s) OR l.keywords_tsv @@ gpr_tsquery(%(q)s))")
        params["q"] = " ".join(q.split())
        order = "ts_rank(l.search_tsv || coalesce(l.keywords_tsv, ''::tsvector), gpr_tsquery(%(q)s)) DESC, l.name, l.id"
    base = (
        "FROM research_line l JOIN research_group g ON g.id = l.group_id JOIN university u ON u.id = g.university_id "
        f"WHERE {' AND '.join(where)}"
    )
    sql = f"""
        SELECT l.id, l.name, l.description, l.category, l.language, l.sdg, l.keywords,
               g.id AS g_id, g.name AS g_name, g.acronym, g.group_type, u.code AS university_code, u.city,
               count(*) OVER () AS total
        {base} ORDER BY {order} LIMIT %(limit)s OFFSET %(offset)s"""
    params |= {"limit": limit, "offset": offset}
    with get_pool(request).connection() as conn:
        rows = conn.execute(sql, params).fetchall()
        total = rows[0]["total"] if rows else conn.execute(f"SELECT count(*) AS n {base}", params).fetchone()["n"]
    items = [
        LineItem(
            id=r["id"],
            name=r["name"],
            description=r["description"],
            category=r["category"],
            language=r["language"],
            sdg=list(r["sdg"] or []),
            keywords=list(r["keywords"] or []),
            group=LineGroupRef(
                id=r["g_id"],
                name=r["g_name"],
                acronym=r["acronym"],
                group_type=r["group_type"],
                university_code=r["university_code"],
                city=r["city"],
            ),
        )  # fmt: skip
        for r in rows
    ]
    return LinesResponse(total=total, limit=limit, offset=offset, items=items)
