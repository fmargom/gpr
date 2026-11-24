"""/network: grafo "micelio" de colaboración entre grupos (SCRUM-121).

Dos grupos quedan unidos cuando comparten al menos un proyecto (`group_project`) o una publicación
(`group_publication`). Las aristas se agregan por pareja (sin repetir) y se ordenan por peso; solo cuentan
grupos activos y no duplicados. Los nodos son los extremos de las aristas devueltas más, si se pide
`university`, todos los grupos activos de esa universidad (para el zoom del atlas).
"""

from __future__ import annotations

from fastapi import APIRouter, Query, Request
from pydantic import BaseModel, Field

from .universities import ACTIVE, get_pool

router = APIRouter(tags=["network"])

MAX_EDGES = 1000
MAX_NODES = 600


class NetworkNode(BaseModel):
    id: int
    name: str
    acronym: str | None = None
    university_code: str
    area: str | None = None
    lines: int = Field(ge=0)
    researchers: int = Field(ge=0)
    publications: int = Field(ge=0)
    projects: int = Field(ge=0)


class NetworkEdge(BaseModel):
    source: int = Field(description="id del grupo con id menor")
    target: int
    shared_projects: int = Field(ge=0)
    shared_publications: int = Field(ge=0)
    weight: int = Field(ge=1, description="shared_projects + shared_publications")


class Network(BaseModel):
    nodes: list[NetworkNode]
    edges: list[NetworkEdge]
    truncated: bool = Field(description="Hay más aristas que el límite pedido")


EDGES_SQL = f"""
WITH proj AS (
    SELECT a.group_id AS s, b.group_id AS t, count(*) AS n
    FROM group_project a JOIN group_project b ON b.project_id = a.project_id AND a.group_id < b.group_id
    GROUP BY 1, 2
), pub AS (
    SELECT a.group_id AS s, b.group_id AS t, count(*) AS n
    FROM group_publication a
    JOIN group_publication b ON b.publication_id = a.publication_id AND a.group_id < b.group_id
    GROUP BY 1, 2
), pairs AS (
    SELECT coalesce(proj.s, pub.s) AS s, coalesce(proj.t, pub.t) AS t,
           coalesce(proj.n, 0) AS shared_projects, coalesce(pub.n, 0) AS shared_publications
    FROM proj FULL JOIN pub ON pub.s = proj.s AND pub.t = proj.t
)
SELECT p.s AS source, p.t AS target, p.shared_projects, p.shared_publications,
       p.shared_projects + p.shared_publications AS weight
FROM pairs p
JOIN research_group g ON g.id = p.s AND {ACTIVE}
JOIN research_group h ON h.id = p.t AND h.active AND h.duplicate_of IS NULL
JOIN university ug ON ug.id = g.university_id
JOIN university uh ON uh.id = h.university_id
WHERE %(university)s::text IS NULL OR upper(%(university)s) IN (ug.code, uh.code)
ORDER BY weight DESC, source, target
LIMIT %(limit)s
"""

NODES_SQL = f"""
SELECT g.id, g.name, g.acronym, u.code AS university_code, nullif(g.area, '') AS area,
       s.lines, s.researchers, s.publications, s.projects
FROM research_group g
JOIN university u ON u.id = g.university_id
JOIN gpr_group_stats s ON s.group_id = g.id
WHERE {ACTIVE}
  AND (g.id = ANY(%(ids)s) OR (%(university)s::text IS NOT NULL AND u.code = upper(%(university)s)))
ORDER BY u.code, g.area NULLS LAST, g.name
LIMIT %(max_nodes)s
"""


def fetch_network(conn, limit: int, university: str | None = None) -> Network:
    rows = conn.execute(EDGES_SQL, {"university": university, "limit": limit + 1}).fetchall()
    truncated = len(rows) > limit
    edges = [NetworkEdge(**r) for r in rows[:limit]]
    ids = sorted({e.source for e in edges} | {e.target for e in edges})
    nodes = [
        NetworkNode(**r)
        for r in conn.execute(NODES_SQL, {"ids": ids, "university": university, "max_nodes": MAX_NODES})
    ]
    known = {n.id for n in nodes}
    edges = [e for e in edges if e.source in known and e.target in known]
    return Network(nodes=nodes, edges=edges, truncated=truncated)


@router.get("/network", response_model=Network)
def network(
    request: Request,
    limit: int = Query(300, ge=1, le=MAX_EDGES, description="Máximo de aristas (las de más peso)"),
    university: str | None = Query(None, min_length=2, max_length=12, description="Código (UPV)"),
) -> Network:
    """Grafo de grupos que comparten proyectos o publicaciones. Vacío si aún no hay datos."""
    with get_pool(request).connection() as conn:
        return fetch_network(conn, limit, university)
