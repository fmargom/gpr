"""Carga de proyectos CORDIS en la base de datos (SCRUM-105).

    DATABASE_URL=postgresql://... uv run python -m pipeline.cordis_load [--date 2026-11-07]

Hermano de pipeline.load_publications: lee data/dataset/<fecha>/projects*.csv (los escribe
pipeline.enrich_cordis), COPY a tablas temporales + INSERT ... ON CONFLICT, todo en una transacción.
Claves naturales: project = (source, external_id); group_project = (grupo, proyecto). Registra la procedencia
en source_record (entity_type 'project', source_name 'cordis'). Los vínculos solo se cargan para grupos que ya
estén en la BD (pipeline.load del mismo dataset).
"""

from __future__ import annotations

import argparse
import json
import os
from pathlib import Path

import psycopg

from .load import DATASETS, ROOT, latest_dataset

STAGING = {
    "projects": "source text, external_id text, title text, acronym text, description text, programme text, "
    "funding_scheme text, start_date date, end_date date, budget_eur numeric(14, 2), url text, source_url text, "
    "retrieved_at timestamptz",
    "projects_groups": "university_code text, group_external_id text, source text, external_id text, role text, "
    "score real, method text, source_url text",
}

UPSERTS = {
    "projects": """
        INSERT INTO project (source, external_id, title, acronym, description, programme, funder, start_date,
            end_date, budget_eur, url, source_url, retrieved_at)
        SELECT source, external_id, title, acronym, description, programme,
            CASE WHEN source = 'cordis' THEN 'European Commission (' || coalesce(programme, '?') || ')' END,
            start_date, end_date, budget_eur, url, source_url, retrieved_at
        FROM stg_projects
        ON CONFLICT (source, external_id) DO UPDATE SET title = EXCLUDED.title, acronym = EXCLUDED.acronym,
            description = EXCLUDED.description, programme = EXCLUDED.programme,
            funder = coalesce(EXCLUDED.funder, project.funder),
            start_date = EXCLUDED.start_date, end_date = EXCLUDED.end_date, budget_eur = EXCLUDED.budget_eur,
            url = EXCLUDED.url, source_url = EXCLUDED.source_url, retrieved_at = EXCLUDED.retrieved_at,
            -- si cambia el texto, el embedding queda obsoleto
            embedding = CASE WHEN project.title IS DISTINCT FROM EXCLUDED.title
                              OR project.description IS DISTINCT FROM EXCLUDED.description
                             THEN NULL ELSE project.embedding END;
        INSERT INTO source_record (entity_type, entity_id, source_name, source_url, retrieved_at)
        SELECT 'project', p.id, s.source, s.source_url, s.retrieved_at
        FROM stg_projects s JOIN project p ON p.source = s.source AND p.external_id = s.external_id
        ON CONFLICT (entity_type, entity_id, source_name, source_url) DO UPDATE
            SET retrieved_at = EXCLUDED.retrieved_at""",
    "projects_groups": """
        INSERT INTO group_project (group_id, project_id, role, source_url, retrieved_at)
        SELECT DISTINCT ON (g.id, p.id) g.id, p.id, s.role, s.source_url, p.retrieved_at
        FROM stg_projects_groups s
        JOIN university u ON u.code = s.university_code
        JOIN research_group g ON g.university_id = u.id AND g.external_id = s.group_external_id
        JOIN project p ON p.source = s.source AND p.external_id = s.external_id
        ORDER BY g.id, p.id, s.score DESC
        ON CONFLICT (group_id, project_id) DO UPDATE SET role = EXCLUDED.role, source_url = EXCLUDED.source_url,
            retrieved_at = EXCLUDED.retrieved_at""",
}

TABLES = {"projects": "project", "projects_groups": "group_project"}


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
    if not (dataset / "projects.csv").exists():
        raise SystemExit(f"No hay projects.csv en {dataset}. Ejecuta antes pipeline.enrich_cordis.")
    with psycopg.connect(args.database_url) as conn:
        report = load(conn, dataset)
    print(f"Dataset: {dataset.relative_to(ROOT)}")
    print(json.dumps(report, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
