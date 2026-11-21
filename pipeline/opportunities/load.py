"""Salida y carga idempotente de oportunidades (upsert por (source, url) en la tabla `opportunity`).

    uv run python -m pipeline.opportunities.load --date 2026-11-21 --database-url "$DATABASE_URL"

Los conectores escriben data/cache/opportunities/<fecha>/<source>.jsonl; este módulo los carga en una transacción
y registra la procedencia en source_record (entity_type = 'opportunity').
"""

from __future__ import annotations

import argparse
import json
import os
from collections.abc import Iterable
from datetime import date
from pathlib import Path

import psycopg

from .model import OpportunityRecord

ROOT = Path(__file__).resolve().parents[2]
OUT_DIR = ROOT / "data" / "cache" / "opportunities"  # se regenera; no se versiona
COLUMNS = (
    "type",
    "title",
    "organization",
    "description",
    "eligibility",
    "level",
    "location",
    "deadline",
    "status",
    "url",
    "source",
    "source_url",
    "retrieved_at",
)

UPSERT = f"""
    INSERT INTO opportunity ({", ".join(COLUMNS)})
    VALUES ({", ".join(f"%({c})s" for c in COLUMNS)})
    ON CONFLICT (source, url) DO UPDATE SET
        {", ".join(f"{c} = EXCLUDED.{c}" for c in COLUMNS if c not in ("source", "url"))}
    RETURNING id"""

TRACE = """
    INSERT INTO source_record (entity_type, entity_id, source_name, source_url, retrieved_at)
    VALUES ('opportunity', %(id)s, %(source)s, %(source_url)s, %(retrieved_at)s)
    ON CONFLICT (entity_type, entity_id, source_name, source_url) DO UPDATE SET retrieved_at = EXCLUDED.retrieved_at"""


def dedupe(records: Iterable[OpportunityRecord]) -> list[OpportunityRecord]:
    """Una fila por (source, url); gana la última (evita 'ON CONFLICT ... affect row a second time')."""
    by_key = {(r.source, r.url): r for r in records}
    return list(by_key.values())


def write_jsonl(records: list[OpportunityRecord], source: str, day: date | None = None) -> Path:
    path = OUT_DIR / (day or date.today()).isoformat() / f"{source}.jsonl"
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8") as f:
        for r in records:
            f.write(json.dumps(r.as_row(), ensure_ascii=False) + "\n")
    return path


def read_jsonl(path: Path) -> list[dict]:
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def upsert_rows(conn: psycopg.Connection, rows: list[dict]) -> int:
    with conn.cursor() as cur:
        for row in rows:
            cur.execute(UPSERT, row)
            opp_id = cur.fetchone()[0]
            cur.execute(TRACE, {**row, "id": opp_id})
    return len(rows)


def upsert(database_url: str, records: list[OpportunityRecord]) -> int:
    rows = [r.as_row() for r in dedupe(records)]
    with psycopg.connect(database_url) as conn:  # una transacción; commit al salir sin error
        return upsert_rows(conn, rows)


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--date", default=date.today().isoformat())
    ap.add_argument("--database-url", default=os.environ.get("DATABASE_URL"))
    args = ap.parse_args()
    if not args.database_url:
        ap.error("falta --database-url o DATABASE_URL")
    files = sorted((OUT_DIR / args.date).glob("*.jsonl"))
    with psycopg.connect(args.database_url) as conn:
        for f in files:
            rows = list({(r["source"], r["url"]): r for r in read_jsonl(f)}.values())
            print(f"{f.name}: {upsert_rows(conn, rows)} oportunidades")


if __name__ == "__main__":
    main()
