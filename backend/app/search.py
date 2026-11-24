"""Endpoint /search (SCRUM-79): búsqueda de grupos con filtros (SCRUM-42; tipo de grupo: SCRUM-64).

Tres modos (`mode`):
- `lexical`  (SCRUM-41): palabras de la consulta en nombre, descripción, área y líneas.
- `semantic` (SCRUM-45): similitud coseno entre el embedding de la consulta y los de líneas y grupos.
- `hybrid`: el recomendador sin perfil (semántica + léxica ponderadas, backend/app/ranking.py).

Filtros de servidor (SCRUM-127) además de universidad, ciudad y tipo: `area`, `sdg`, `active` y `unit_id` (SCRUM-136).
Se aplican sobre una
ventana de candidatos (FILTER_WINDOW) de la búsqueda base, así que `total` cuenta los que pasan el filtro dentro
de esa ventana. Cada resultado trae área, vigencia, ODS dominante y recuentos (para el explorador).

Si el modelo de embeddings no está disponible, `semantic` e `hybrid` degradan a `lexical` (el campo `mode`
de la respuesta dice qué se usó realmente).
"""

from __future__ import annotations

from typing import Annotated, Literal

from fastapi import APIRouter, Query, Request
from pydantic import AfterValidator, BaseModel, Field

from .db import DatabaseUnavailable
from .embeddings import to_pgvector
from .groups import filter_ids, filter_sql, group_summaries
from .ranking import LEXICAL_SQL, SEM_HIGH, SEM_LOW, SEMANTIC_SQL, rank, rescale

router = APIRouter()


def _university_code(v: str) -> str:
    """Código de universidad del catálogo (data/universities.csv), sin distinguir mayúsculas."""
    from connectors.models import known_universities

    code = str(v).strip().upper()
    if code not in known_universities():
        raise ValueError(f"universidad desconocida: {v!r}; disponibles: {sorted(known_universities())}")
    return code


UniversityCode = Annotated[str, AfterValidator(_university_code)]
GroupType = Literal["group", "institute", "department", "centre", "other"]
SearchMode = Literal["lexical", "semantic", "hybrid"]
MatchedField = Literal[
    "group.name", "group.description", "group.area", "line.name", "line.description", "line.keywords", "semantic"
]  # fmt: skip

# En modo semántico solo se listan los grupos con similitud apreciable (coseno ≥ 0,80 ≈ 20 % de la escala 0–1)
SEMANTIC_MIN_SCORE = 0.80
# Candidatos que se piden a la búsqueda base cuando hay filtros de área/ODS/vigencia (search_lexical admite 100).
FILTER_WINDOW = 100


class MatchedLine(BaseModel):
    line_id: int
    name: str
    score: float
    match: Literal["lexical", "semantic"] = "lexical"
    keywords: list[str] = Field(default_factory=list, description="Palabras clave de la línea que casan (SCRUM-136)")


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
    matched_fields: list[MatchedField] = Field(
        description="Evidencia: campos donde coincide la consulta (`semantic`: coincide por significado)"
    )
    matched_lines: list[MatchedLine] = Field(description="Hasta 3 líneas del grupo que mejor coinciden")
    area: str | None = None
    active: bool | None = Field(default=None, description="Vigente en su portal oficial (SCRUM-126)")
    dominant_sdg: int | None = Field(default=None, description="ODS más frecuente entre sus líneas")
    sdgs: list[int] = Field(default_factory=list, description="ODS distintos de sus líneas")
    n_lines: int | None = None
    n_researchers: int | None = None
    n_publications: int | None = None
    n_projects: int | None = None
    unit_id: int | None = Field(default=None, description="Unidad organizativa (SCRUM-136)")
    unit_name: str | None = None
    parent_unit_name: str | None = Field(default=None, description="Unidad de la que depende la unidad del grupo")


class SearchResponse(BaseModel):
    query: str
    mode: SearchMode
    total: int
    limit: int
    offset: int
    results: list[SearchResult]


def lexical_search(
    pool,
    q: str,
    *,
    universities: list[str] | None = None,
    cities: list[str] | None = None,
    group_types: list[str] | None = None,
    limit: int = 10,
    offset: int = 0,
) -> list[dict]:
    """Filas de `search_lexical` (incluye `total_count`)."""
    if pool is None:
        raise DatabaseUnavailable("DATABASE_URL no configurada")
    try:
        with pool.connection() as conn:
            return conn.execute(
                LEXICAL_SQL,
                {
                    "q": q,
                    "universities": universities,
                    "cities": cities,
                    "group_types": group_types,
                    "limit": limit,
                    "offset": offset,
                },
            ).fetchall()
    except Exception as exc:  # psycopg / pool timeout
        raise DatabaseUnavailable(str(exc)) from exc


def semantic_search(
    pool,
    embedder,
    q: str,
    *,
    universities: list[str] | None = None,
    cities: list[str] | None = None,
    group_types: list[str] | None = None,
    limit: int = 10,
    offset: int = 0,
    min_score: float = SEMANTIC_MIN_SCORE,
) -> list[dict]:
    """Top-N de `search_semantic_groups` con la similitud coseno en `score` (incluye `total_count`)."""
    if pool is None:
        raise DatabaseUnavailable("DATABASE_URL no configurada")
    vec = to_pgvector(embedder.encode([q], kind="query")[0])
    try:
        with pool.connection() as conn:
            return conn.execute(
                SEMANTIC_SQL,
                {
                    "vec": vec,
                    "universities": universities,
                    "cities": cities,
                    "group_types": group_types,
                    "limit": limit,
                    "offset": offset,
                    "min_score": min_score,
                },
            ).fetchall()
    except Exception as exc:
        raise DatabaseUnavailable(str(exc)) from exc


@router.get(
    "/search", response_model=SearchResponse, summary="Búsqueda de grupos y líneas (léxica, semántica o híbrida)"
)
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
    area: Annotated[
        list[Annotated[str, Field(min_length=1, max_length=200)]] | None,
        Query(description="Filtrar por área del grupo (exacta, sin distinguir acentos)"),
    ] = None,
    sdg: Annotated[
        list[Annotated[int, Field(ge=1, le=17)]] | None, Query(description="Filtrar por ODS de alguna línea")
    ] = None,
    active: Annotated[bool | None, Query(description="true: solo vigentes; false: solo en reposo")] = None,
    unit_id: Annotated[
        list[Annotated[int, Field(ge=1)]] | None, Query(description="Filtrar por unidad organizativa (SCRUM-136)")
    ] = None,
    mode: Annotated[SearchMode, Query(description="lexical (palabras), semantic (significado) o hybrid")] = "lexical",
    limit: Annotated[int, Query(ge=1, le=50)] = 10,
    offset: Annotated[int, Query(ge=0, le=1000)] = 0,
) -> SearchResponse:
    q = " ".join(q.split())
    pool = request.app.state.pool
    embedder = request.app.state.embeddings.get() if mode != "lexical" else None
    filters = {"universities": university, "cities": city, "group_types": group_type}
    extra_where, extra_params = filter_sql(areas=area, sdgs=sdg, active=active, unit_ids=unit_id)
    # Con filtros extra se pide una ventana de candidatos y se pagina tras filtrar.
    window = {"limit": FILTER_WINDOW, "offset": 0} if extra_where else {"limit": limit, "offset": offset}

    if embedder is not None and mode == "hybrid":
        ranked = rank(pool, embedder, query=q, **window, **filters)
        results = [
            SearchResult(
                **r.model_dump(include=set(SearchResult.model_fields) - {"matched_fields", "matched_lines"}),
                matched_fields=[*r.matched_fields, *(["semantic"] if (r.components.semantic or 0) >= 0.5 else [])],
                matched_lines=[MatchedLine(**ln.model_dump()) for ln in r.evidence.lines],
            )
            for r in ranked.results
        ]
        used, total = "hybrid", ranked.total
    elif embedder is not None and mode == "semantic":
        rows = semantic_search(pool, embedder, q, **window, **filters)
        results = [
            SearchResult(
                **{k: v for k, v in r.items() if k not in ("total_count", "matched_lines", "score")},
                score=round(rescale(r["score"], SEM_LOW, SEM_HIGH), 4),
                matched_fields=["semantic"],
                matched_lines=[MatchedLine(**ml, match="semantic") for ml in r["matched_lines"] or []],
            )
            for r in rows
        ]
        used, total = "semantic", rows[0]["total_count"] if rows else 0
    else:
        rows = lexical_search(pool, q, **window, **filters)
        results = [SearchResult(**{k: v for k, v in r.items() if k != "total_count"}) for r in rows]
        used, total = "lexical", rows[0]["total_count"] if rows else 0

    results, total = enrich(pool, results, total, extra_where, extra_params, limit, offset)
    return SearchResponse(query=q, mode=used, total=total, limit=limit, offset=offset, results=results)


def enrich(
    pool, results: list[SearchResult], total: int, where: list[str], params: dict, limit: int, offset: int
) -> tuple[list[SearchResult], int]:
    """Aplica los filtros extra (si los hay) y añade área, vigencia, ODS y recuentos a la página devuelta."""
    if not results:
        return results, total
    try:
        with pool.connection() as conn:
            if where:
                keep = filter_ids(conn, [r.group_id for r in results], where, params)
                results = [r for r in results if r.group_id in keep]
                total = len(results)
                results = results[offset : offset + limit]
            info = group_summaries(conn, [r.group_id for r in results])
    except Exception as exc:  # psycopg / pool timeout
        raise DatabaseUnavailable(str(exc)) from exc
    return [r.model_copy(update=info.get(r.group_id, {})) for r in results], total
