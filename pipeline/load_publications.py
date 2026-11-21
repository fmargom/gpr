"""Carga de publicaciones OpenAlex en la base de datos (SCRUM-104).

    DATABASE_URL=postgresql://... uv run python -m pipeline.load_publications [--date 2026-11-07]

Hermano de pipeline.load: lee data/dataset/<fecha>/publications*.csv (los escribe pipeline.enrich_openalex),
COPY a tablas temporales + INSERT ... ON CONFLICT, todo en una transacción. Claves naturales:
publication = openalex_id; researcher_publication = (investigador, trabajo); group_publication = (grupo, trabajo).
Registra la procedencia en source_record (source_name = 'openalex'). Requiere que el dataset de grupos e
investigadores de la misma fecha ya esté cargado con pipeline.load.
"""

from __future__ import annotations

import argparse
import json
import os
from pathlib import Path

import psycopg

from .load import DATASETS, ROOT, latest_dataset

STAGING = {
    "publications": "openalex_id text, doi text, title text, year smallint, venue text, pub_type text, "
    "cited_by_count integer, topics text, url text, source_url text, retrieved_at timestamptz",
    "publications_researchers": "university_code text, researcher_key text, openalex_id text, "
    "author_position smallint, source_url text, retrieved_at timestamptz",
    "publications_groups": "university_code text, group_external_id text, openalex_id text, source_url text, "
    "retrieved_at timestamptz",
}

UPSERTS = {
    # Un DOI ya usado por otro trabajo (otro openalex_id) se deja a NULL para no romper la unicidad.
    "publications": """
        INSERT INTO publication (openalex_id, doi, title, year, venue, pub_type, cited_by_count, topics, url,
            source_url, retrieved_at)
        SELECT s.openalex_id,
            CASE WHEN EXISTS (SELECT 1 FROM publication p WHERE p.doi = s.doi
                              AND p.openalex_id IS DISTINCT FROM s.openalex_id) THEN NULL ELSE s.doi END,
            s.title, s.year, s.venue, s.pub_type, coalesce(s.cited_by_count, 0), s.topics, s.url, s.source_url,
            s.retrieved_at
        FROM stg_publications s
        ON CONFLICT (openalex_id) DO UPDATE SET doi = coalesce(EXCLUDED.doi, publication.doi),
            title = EXCLUDED.title, year = EXCLUDED.year, venue = EXCLUDED.venue, pub_type = EXCLUDED.pub_type,
            cited_by_count = EXCLUDED.cited_by_count, topics = EXCLUDED.topics, url = EXCLUDED.url,
            source_url = EXCLUDED.source_url, retrieved_at = EXCLUDED.retrieved_at;
        INSERT INTO source_record (entity_type, entity_id, source_name, source_url, retrieved_at)
        SELECT 'publication', p.id, 'openalex', s.source_url, s.retrieved_at
        FROM stg_publications s JOIN publication p ON p.openalex_id = s.openalex_id
        ON CONFLICT (entity_type, entity_id, source_name, source_url) DO UPDATE
            SET retrieved_at = EXCLUDED.retrieved_at""",
    "publications_researchers": """
        INSERT INTO researcher_publication (researcher_id, publication_id, author_position, source_url,
            retrieved_at)
        SELECT DISTINCT ON (r.id, p.id) r.id, p.id, s.author_position, s.source_url, s.retrieved_at
        FROM stg_publications_researchers s
        JOIN university u ON u.code = s.university_code
        JOIN researcher r ON r.university_id = u.id
             AND (r.external_id = s.researcher_key
                  OR (r.external_id IS NULL AND r.normalized_name = s.researcher_key))
        JOIN publication p ON p.openalex_id = s.openalex_id
        ORDER BY r.id, p.id
        ON CONFLICT (researcher_id, publication_id) DO UPDATE SET author_position = EXCLUDED.author_position,
            source_url = EXCLUDED.source_url, retrieved_at = EXCLUDED.retrieved_at""",
    "publications_groups": """
        INSERT INTO group_publication (group_id, publication_id, source_url, retrieved_at)
        SELECT DISTINCT ON (g.id, p.id) g.id, p.id, s.source_url, s.retrieved_at
        FROM stg_publications_groups s
        JOIN university u ON u.code = s.university_code
        JOIN research_group g ON g.university_id = u.id AND g.external_id = s.group_external_id
        JOIN publication p ON p.openalex_id = s.openalex_id
        ORDER BY g.id, p.id
        ON CONFLICT (group_id, publication_id) DO UPDATE SET source_url = EXCLUDED.source_url,
            retrieved_at = EXCLUDED.retrieved_at""",
}

TABLES = {
    "publications": "publication",
    "publications_researchers": "researcher_publication",
    "publications_groups": "group_publication",
}


def load(conn: psycopg.Connection, dataset: Path) -> dict:
    report: dict[str, dict[str, int]] = {}
    with conn.transaction(), conn.cursor() as cur:
        cur.execute("SET LOCAL search_path = public, extensions")
        for kind, cols in STAGING.items():
            cur.execute(f"CREATE TEMP TABLE stg_{kind} ({cols}) ON COMMIT DROP")
            with (dataset / f"{kind}.csv").open("rb") as fh:
                with cur.copy(f"COPY stg_{kind} FROM STDIN WITH (FORMAT csv, HEADER true)") as copy:
                    while chunk := fh.read(1 << 16):
                        copy.write(chunk)
            cur.execute(f"SELECT count(*) FROM stg_{kind}")
            n_input = cur.fetchone()[0]
            cur.execute(UPSERTS[kind])
            cur.execute(f"SELECT count(*) FROM {TABLES[kind]}")
            report[kind] = {"en_dataset": n_input, "total_en_bd": cur.fetchone()[0]}
    return report


def main(argv: list[str] | None = None) -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--date", help="carpeta de data/dataset/ (por defecto, la más reciente)")
    ap.add_argument("--database-url", default=os.environ.get("DATABASE_URL"))
    args = ap.parse_args(argv)
    if not args.database_url:
        raise SystemExit("Falta DATABASE_URL")
    dataset = DATASETS / args.date if args.date else latest_dataset()
    if not (dataset / "publications.csv").exists():
        raise SystemExit(f"No hay publications.csv en {dataset}. Ejecuta antes pipeline.enrich_openalex.")
    with psycopg.connect(args.database_url) as conn:
        report = load(conn, dataset)
    print(f"Dataset: {dataset.relative_to(ROOT)}")
    print(json.dumps(report, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
