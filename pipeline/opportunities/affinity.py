"""Embeddings de oportunidades y afinidad oportunidad <-> grupo (SCRUM-108).

    uv run python -m pipeline.opportunities.affinity --database-url "$DATABASE_URL" [--top 5] [--min-score 0.84]

1. Calcula `opportunity.embedding` (multilingual-e5-small, prefijo "passage: ", mismo modelo que grupos y líneas)
   para las oportunidades sin vector (o todas con --force).
2. Recalcula `opportunity_group`: para cada oportunidad, los `top` grupos activos más cercanos (coseno) con
   score >= `min_score`. Se borra y reescribe en una transacción: ejecutarlo dos veces da el mismo resultado.
"""

from __future__ import annotations

import argparse
import json
import os

import psycopg

from backend.app.embeddings import Embedder, to_pgvector

TOP_N = 5
# E5 da cosenos altos incluso entre textos poco relacionados: con los datos reales (212 oportunidades × 1.958 grupos)
# la mediana de cualquier par es 0,805 y el p95 0,836, así que 0,80 no filtraba nada. 0,84 (> p95) conserva el 92 %
# de los enlaces top-5 y deja con algún grupo a 206 de 212 oportunidades (SCRUM-108, docs/evaluacion/evaluacion-v1.md).
MIN_SCORE = 0.84


def opportunity_text(title: str, organization: str | None, description: str | None, level: str | None) -> str:
    return ". ".join(p.strip() for p in (title, organization, level, description) if p and p.strip())[:2000]


def embed_opportunities(conn: psycopg.Connection, embedder=None, force: bool = False) -> int:
    where = "" if force else "WHERE embedding IS NULL"
    rows = conn.execute(f"SELECT id, title, organization, description, level FROM opportunity {where}").fetchall()
    if not rows:
        return 0
    if embedder is None:
        embedder = Embedder(variant="fp32")
    vectors = embedder.encode([opportunity_text(*r[1:]) for r in rows], kind="passage")
    with conn.transaction(), conn.cursor() as cur:
        cur.executemany(
            "UPDATE opportunity SET embedding = %s::extensions.vector WHERE id = %s",
            [(to_pgvector(v), r[0]) for r, v in zip(rows, vectors, strict=True)],
        )
    return len(rows)


LINK = """
    INSERT INTO opportunity_group (opportunity_id, group_id, score)
    SELECT o.id, g.id, g.score
    FROM opportunity o
    CROSS JOIN LATERAL (
        SELECT rg.id, (1 - (rg.embedding OPERATOR(extensions.<=>) o.embedding))::real AS score
        FROM research_group rg
        WHERE rg.active AND rg.duplicate_of IS NULL AND rg.embedding IS NOT NULL
        ORDER BY rg.embedding OPERATOR(extensions.<=>) o.embedding
        LIMIT %(top)s
    ) g
    WHERE o.embedding IS NOT NULL AND g.score >= %(min_score)s"""


def link_groups(conn: psycopg.Connection, top: int = TOP_N, min_score: float = MIN_SCORE) -> int:
    with conn.transaction():
        conn.execute("DELETE FROM opportunity_group")
        return conn.execute(LINK, {"top": top, "min_score": min_score}).rowcount


def run(conn: psycopg.Connection, embedder=None, force: bool = False, top: int = TOP_N, min_score: float = MIN_SCORE):
    embedded = embed_opportunities(conn, embedder, force)
    links = link_groups(conn, top, min_score)
    total, with_emb = conn.execute("SELECT count(*), count(embedding) FROM opportunity").fetchone()
    return {"embebidas": embedded, "con_embedding": with_emb, "total": total, "enlaces": links}


def main(argv: list[str] | None = None) -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--database-url", default=os.environ.get("DATABASE_URL"))
    ap.add_argument("--force", action="store_true", help="recalcula todos los embeddings")
    ap.add_argument("--top", type=int, default=TOP_N)
    ap.add_argument("--min-score", type=float, default=MIN_SCORE)
    args = ap.parse_args(argv)
    if not args.database_url:
        raise SystemExit("Falta DATABASE_URL")
    with psycopg.connect(args.database_url) as conn:
        report = run(conn, force=args.force, top=args.top, min_score=args.min_score)
    print(json.dumps(report, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
