"""Resumen del feedback humano de las recomendaciones (SCRUM-129, REC-10).

    DATABASE_URL=postgresql://... uv run python -m evaluation.feedback_report [--min-votes 3] [--json]

Agrupa `recommendation_feedback` por versión de pesos y por grupo: votos, 👍, 👎 y aprobación (proporción de 👍).
Los grupos con más 👎 son los candidatos a revisar (ver docs/desarrollo/ranking.md, "Feedback humano").
"""

from __future__ import annotations

import argparse
import json
import os

import psycopg
from psycopg.rows import dict_row

BY_VERSION = """
    SELECT coalesce(weights_version, '?') AS weights_version, count(*) AS votes,
           count(*) FILTER (WHERE rating = 1) AS up, count(*) FILTER (WHERE rating = -1) AS down,
           round(avg((rating + 1) / 2.0), 3)::float AS approval
    FROM recommendation_feedback GROUP BY 1 ORDER BY 1"""

BY_GROUP = """
    SELECT f.group_id, g.name, u.code AS university, coalesce(f.weights_version, '?') AS weights_version,
           count(*) AS votes, count(*) FILTER (WHERE f.rating = 1) AS up,
           count(*) FILTER (WHERE f.rating = -1) AS down, round(avg((f.rating + 1) / 2.0), 3)::float AS approval
    FROM recommendation_feedback f
    JOIN research_group g ON g.id = f.group_id JOIN university u ON u.id = g.university_id
    GROUP BY 1, 2, 3, 4 HAVING count(*) >= %s
    ORDER BY approval, votes DESC, f.group_id"""


def summarize(conn, min_votes: int = 1) -> dict:
    with conn.cursor(row_factory=dict_row) as cur:
        by_version = cur.execute(BY_VERSION).fetchall()
        by_group = cur.execute(BY_GROUP, (min_votes,)).fetchall()
    return {"by_version": by_version, "by_group": by_group}


def main(argv: list[str] | None = None) -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--database-url", default=os.environ.get("DATABASE_URL"))
    ap.add_argument("--min-votes", type=int, default=1, help="mínimo de votos para listar un grupo")
    ap.add_argument("--json", action="store_true", help="salida JSON")
    args = ap.parse_args(argv)
    if not args.database_url:
        raise SystemExit("Falta DATABASE_URL")
    with psycopg.connect(args.database_url) as conn:
        report = summarize(conn, args.min_votes)
    if args.json:
        print(json.dumps(report, indent=2, ensure_ascii=False))
        return
    print("Por versión de pesos")
    for r in report["by_version"]:
        print(f"  {r['weights_version']:<22} votos={r['votes']:<5} +{r['up']:<4} -{r['down']:<4} aprob={r['approval']}")
    print("\nPor grupo (peor aprobación primero)")
    for r in report["by_group"]:
        print(
            f"  [{r['weights_version']}] {r['university']} #{r['group_id']} {r['name'][:60]:<60} "
            f"votos={r['votes']} +{r['up']} -{r['down']} aprob={r['approval']}"
        )


if __name__ == "__main__":
    main()
