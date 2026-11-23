"""Carga del dataset versionado en la base de datos (SCRUM-36).

    DATABASE_URL=postgresql://... uv run python -m pipeline.load [--date 2026-11-07]

- Lee `data/dataset/<fecha>/*.csv` (por defecto, el más reciente).
- COPY a tablas temporales + INSERT ... ON CONFLICT DO UPDATE: idempotente, sin duplicados.
- Todo en una transacción: o se carga entero o no se carga nada.
- Los grupos que desaparecen de la fuente quedan `active = false` (SCRUM-126).
- Informa del número de registros por entidad (procesados y total en la BD).
"""

from __future__ import annotations

import argparse
import json
import os
from pathlib import Path

import psycopg

from .keywords import update_keywords

ROOT = Path(__file__).resolve().parents[1]
DATASETS = ROOT / "data" / "dataset"

STAGING = {
    "universities": "code text, name text, short_name text, city text, region text, ror_id text, website text, "
    "source_url text, latitude double precision, longitude double precision",
    "groups": "university_code text, external_id text, name text, acronym text, group_type text, description text, "
    "area text, parent_unit text, website text, language text, official_url text, source_url text, "
    "retrieved_at timestamptz",
    "lines": "university_code text, group_external_id text, external_id text, name text, description text, "
    "category text, language text, source_url text, retrieved_at timestamptz",
    "researchers": "university_code text, researcher_key text, external_id text, full_name text, "
    "normalized_name text, position text, profile_url text, source_url text, retrieved_at timestamptz",
    "memberships": "university_code text, group_external_id text, researcher_key text, role text, source_url text, "
    "retrieved_at timestamptz",
    "capabilities": "university_code text, group_external_id text, name text, description text, kind text, "
    "source_url text, retrieved_at timestamptz",
}

UPSERTS = {
    "universities": """
        INSERT INTO university (code, name, short_name, city, region, ror_id, website, source_url,
            latitude, longitude)
        SELECT code, name, short_name, city, region, ror_id, website, source_url, latitude, longitude
        FROM stg_universities
        ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name, short_name = EXCLUDED.short_name,
            city = EXCLUDED.city, region = EXCLUDED.region, ror_id = EXCLUDED.ror_id,
            website = EXCLUDED.website, source_url = EXCLUDED.source_url, retrieved_at = now(),
            latitude = EXCLUDED.latitude, longitude = EXCLUDED.longitude""",
    "groups": """
        INSERT INTO research_group (university_id, external_id, name, acronym, group_type, description, area,
            parent_unit, website, language, official_url, source_url, retrieved_at, active, last_seen_at)
        SELECT u.id, s.external_id, s.name, s.acronym, s.group_type, s.description, s.area, s.parent_unit,
            s.website, s.language, s.official_url, s.source_url, s.retrieved_at, true, now()
        FROM stg_groups s JOIN university u ON u.code = s.university_code
        ON CONFLICT (university_id, external_id) DO UPDATE SET name = EXCLUDED.name,
            acronym = EXCLUDED.acronym, group_type = EXCLUDED.group_type, description = EXCLUDED.description,
            area = EXCLUDED.area, parent_unit = EXCLUDED.parent_unit, website = EXCLUDED.website,
            language = EXCLUDED.language, official_url = EXCLUDED.official_url,
            source_url = EXCLUDED.source_url, retrieved_at = EXCLUDED.retrieved_at,
            active = true, last_seen_at = now();
        -- SCRUM-126: grupos que ya no vienen en la fuente se marcan inactivos (no se borran),
        -- solo en las universidades presentes en este dataset.
        UPDATE research_group g SET active = false
        FROM university u
        WHERE u.id = g.university_id AND g.active
          AND u.code IN (SELECT DISTINCT university_code FROM stg_groups)
          AND NOT EXISTS (SELECT 1 FROM stg_groups s
                          WHERE s.university_code = u.code AND s.external_id = g.external_id)""",
    "lines": """
        INSERT INTO research_line (group_id, external_id, name, description, category, language, source_url,
            retrieved_at)
        SELECT g.id, s.external_id, s.name, s.description, s.category, s.language, s.source_url, s.retrieved_at
        FROM stg_lines s
        JOIN university u ON u.code = s.university_code
        JOIN research_group g ON g.university_id = u.id AND g.external_id = s.group_external_id
        ON CONFLICT (group_id, name) DO UPDATE SET external_id = EXCLUDED.external_id,
            description = EXCLUDED.description, category = EXCLUDED.category, language = EXCLUDED.language,
            source_url = EXCLUDED.source_url, retrieved_at = EXCLUDED.retrieved_at""",
    # Dos sentencias: con id externo y sin él (índices únicos parciales distintos)
    "researchers": """
        INSERT INTO researcher (university_id, external_id, full_name, normalized_name, position, profile_url,
            source_url, retrieved_at)
        SELECT u.id, s.external_id, s.full_name, s.normalized_name, s.position, s.profile_url, s.source_url,
            s.retrieved_at
        FROM stg_researchers s JOIN university u ON u.code = s.university_code
        WHERE s.external_id IS NOT NULL
        ON CONFLICT (university_id, external_id) WHERE external_id IS NOT NULL DO UPDATE SET
            full_name = EXCLUDED.full_name, normalized_name = EXCLUDED.normalized_name,
            position = EXCLUDED.position, profile_url = EXCLUDED.profile_url, source_url = EXCLUDED.source_url,
            retrieved_at = EXCLUDED.retrieved_at;
        INSERT INTO researcher (university_id, external_id, full_name, normalized_name, position, profile_url,
            source_url, retrieved_at)
        SELECT u.id, NULL, s.full_name, s.normalized_name, s.position, s.profile_url, s.source_url, s.retrieved_at
        FROM stg_researchers s JOIN university u ON u.code = s.university_code
        WHERE s.external_id IS NULL
        ON CONFLICT (university_id, normalized_name) WHERE external_id IS NULL DO UPDATE SET
            full_name = EXCLUDED.full_name, position = EXCLUDED.position, profile_url = EXCLUDED.profile_url,
            source_url = EXCLUDED.source_url, retrieved_at = EXCLUDED.retrieved_at""",
    "memberships": """
        INSERT INTO group_researcher (group_id, researcher_id, role, source_url, retrieved_at)
        SELECT DISTINCT ON (g.id, r.id) g.id, r.id, s.role, s.source_url, s.retrieved_at
        FROM stg_memberships s
        JOIN university u ON u.code = s.university_code
        JOIN research_group g ON g.university_id = u.id AND g.external_id = s.group_external_id
        JOIN researcher r ON r.university_id = u.id
             AND (r.external_id = s.researcher_key
                  OR (r.external_id IS NULL AND r.normalized_name = s.researcher_key))
        ORDER BY g.id, r.id,
            array_position(ARRAY['director','member','collaborator','unknown'], s.role)
        ON CONFLICT (group_id, researcher_id) DO UPDATE SET role = EXCLUDED.role,
            source_url = EXCLUDED.source_url, retrieved_at = EXCLUDED.retrieved_at""",
    # SCRUM-128: capacidades por (grupo, nombre). Las que ya no publica la fuente se borran solo en los grupos
    # que vienen en el dataset (son atributos del grupo, no entidades con historia propia).
    "capabilities": """
        INSERT INTO capability (group_id, name, description, kind, source_url, retrieved_at)
        SELECT DISTINCT ON (g.id, s.name) g.id, s.name, s.description, s.kind, s.source_url, s.retrieved_at
        FROM stg_capabilities s
        JOIN university u ON u.code = s.university_code
        JOIN research_group g ON g.university_id = u.id AND g.external_id = s.group_external_id
        ORDER BY g.id, s.name
        ON CONFLICT (group_id, name) DO UPDATE SET description = EXCLUDED.description, kind = EXCLUDED.kind,
            source_url = EXCLUDED.source_url, retrieved_at = EXCLUDED.retrieved_at;
        DELETE FROM capability c
        USING research_group g, university u
        WHERE g.id = c.group_id AND u.id = g.university_id
          AND EXISTS (SELECT 1 FROM stg_groups sg
                      WHERE sg.university_code = u.code AND sg.external_id = g.external_id)
          AND NOT EXISTS (SELECT 1 FROM stg_capabilities s
                          WHERE s.university_code = u.code AND s.group_external_id = g.external_id
                            AND s.name = c.name)""",
}

# SCRUM-129: unidades organizativas a partir de lo que ya da la fuente (sin tocar conectores):
#  1) cada `parent_unit` distinto (nombre normalizado) es una unidad; su tipo se deduce del nombre;
#  2) las estructuras de tipo instituto/departamento/centro (UPV eXplora) son también unidades;
#  3) research_group.unit_id apunta a la unidad de su parent_unit.
_UNIT_NAME = "regexp_replace(btrim({0}), '\\s+', ' ', 'g')"
_UNIT_TYPE = """CASE
    WHEN f_unaccent(lower({0})) ~ '\\m(facultad|facultat|faculty)' THEN 'faculty'
    WHEN f_unaccent(lower({0})) ~ '\\m(escuela|escola|school)' THEN 'school'
    WHEN f_unaccent(lower({0})) ~ '\\m(departamento|departament|department|dpto)' THEN 'department'
    WHEN f_unaccent(lower({0})) ~ '\\m(instituto|institut|institute)' THEN 'institute'
    WHEN f_unaccent(lower({0})) ~ '\\m(centro|centre|center)' THEN 'centre'
    ELSE 'other' END"""
UNITS_SQL = f"""
    INSERT INTO organizational_unit (university_id, name, type, source_url, retrieved_at)
    SELECT DISTINCT ON (u.id, {_UNIT_NAME.format("s.parent_unit")}) u.id, {_UNIT_NAME.format("s.parent_unit")},
        {_UNIT_TYPE.format("s.parent_unit")}, s.source_url, s.retrieved_at
    FROM stg_groups s JOIN university u ON u.code = s.university_code
    WHERE nullif(btrim(s.parent_unit), '') IS NOT NULL
    ORDER BY u.id, {_UNIT_NAME.format("s.parent_unit")}, s.retrieved_at DESC
    ON CONFLICT (university_id, name) DO UPDATE SET retrieved_at = EXCLUDED.retrieved_at;
    INSERT INTO organizational_unit (university_id, name, type, source_url, retrieved_at)
    SELECT DISTINCT ON (u.id, {_UNIT_NAME.format("s.name")}) u.id, {_UNIT_NAME.format("s.name")}, s.group_type,
        s.official_url, s.retrieved_at
    FROM stg_groups s JOIN university u ON u.code = s.university_code
    WHERE s.group_type IN ('institute', 'department', 'centre')
    ORDER BY u.id, {_UNIT_NAME.format("s.name")}, s.retrieved_at DESC
    ON CONFLICT (university_id, name) DO UPDATE SET type = EXCLUDED.type, source_url = EXCLUDED.source_url,
        retrieved_at = EXCLUDED.retrieved_at;
    UPDATE research_group g SET unit_id = ou.id
    FROM stg_groups s JOIN university u ON u.code = s.university_code
    JOIN organizational_unit ou ON ou.university_id = u.id AND ou.name = {_UNIT_NAME.format("s.parent_unit")}
    WHERE g.university_id = u.id AND g.external_id = s.external_id AND g.unit_id IS DISTINCT FROM ou.id"""



def load_units(cur, units_dir: Path | None = None) -> dict:
    """SCRUM-137: jerarquía oficial desde data/units/<CODE>.csv (pipeline.units). Idempotente.

    1) upsert de cada unidad: si ya existe una con el mismo nombre normalizado (p.ej. creada por UNITS_SQL desde
       `parent_unit`) se actualiza esa fila en lugar de duplicarla;
    2) parent_unit_id resuelto por nombre normalizado dentro de la universidad;
    3) research_group.unit_id: `parent_unit` (o, en estructuras instituto/departamento/centro, su propio nombre)
       contra los nombres de unidades: coincidencia exacta normalizada y, si no, similitud >= FUZZY_THRESHOLD.
    """
    from .units import FUZZY_THRESHOLD, UNITS_DIR, normalize, read_csv, similarity

    units_dir = units_dir or UNITS_DIR
    files = sorted(units_dir.glob("*.csv")) if units_dir.exists() else []
    report = {"csv": 0, "upserted": 0, "with_parent": 0, "groups_linked": 0}
    for path in files:
        code = path.stem.upper()
        cur.execute("SELECT id FROM university WHERE code = %s", (code,))
        row = cur.fetchone()
        if not row:
            continue
        uid = row[0]
        rows = read_csv(path)
        report["csv"] += 1
        cur.execute("SELECT id, name FROM organizational_unit WHERE university_id = %s", (uid,))
        ids = {normalize(name): i for i, name in cur.fetchall()}
        for r in rows:
            key = normalize(r["name"])
            if key in ids:
                cur.execute(
                    "UPDATE organizational_unit SET type = %s, source_url = %s, retrieved_at = %s WHERE id = %s",
                    (r["type"], r["source_url"] or None, r["retrieved_at"], ids[key]),
                )
            else:
                cur.execute(
                    "INSERT INTO organizational_unit (university_id, name, type, source_url, retrieved_at) "
                    "VALUES (%s, %s, %s, %s, %s) ON CONFLICT (university_id, name) DO UPDATE SET type = EXCLUDED.type "
                    "RETURNING id",
                    (uid, r["name"], r["type"], r["source_url"] or None, r["retrieved_at"]),
                )
                ids[key] = cur.fetchone()[0]
            report["upserted"] += 1
        for r in rows:
            parent = ids.get(normalize(r["parent_name"])) if r["parent_name"] else None
            if parent == ids[normalize(r["name"])]:
                parent = None
            cur.execute(
                "UPDATE organizational_unit SET parent_unit_id = %s WHERE id = %s AND parent_unit_id IS DISTINCT FROM %s",
                (parent, ids[normalize(r["name"])], parent),
            )
            report["with_parent"] += parent is not None
        # Vínculo de grupos
        cur.execute("SELECT id, name, type FROM organizational_unit WHERE university_id = %s", (uid,))
        units = [(i, n, normalize(n), t) for i, n, t in cur.fetchall()]
        exact = {k: i for i, _, k, _ in units}
        cur.execute(
            "SELECT id, parent_unit, name, group_type FROM research_group WHERE university_id = %s", (uid,)
        )
        for gid, parent_unit, name, gtype in cur.fetchall():
            target = parent_unit if parent_unit and parent_unit.strip() else None
            if target is None and gtype in ("institute", "department", "centre"):
                target = name
            if not target:
                continue
            key = normalize(target)
            unit = exact.get(key)
            if unit is None:
                best = max(units, key=lambda u: similarity(u[1], target), default=None)
                if best and similarity(best[1], target) >= FUZZY_THRESHOLD:
                    unit = best[0]
            if unit is not None:
                cur.execute(
                    "UPDATE research_group SET unit_id = %s WHERE id = %s AND unit_id IS DISTINCT FROM %s",
                    (unit, gid, unit),
                )
                report["groups_linked"] += 1
    return report


# Ficheros que pueden faltar en datasets antiguos (se omiten sin error).
OPTIONAL = {"capabilities"}

TABLES = {
    "universities": "university",
    "groups": "research_group",
    "lines": "research_line",
    "researchers": "researcher",
    "memberships": "group_researcher",
    "capabilities": "capability",
}


def latest_dataset() -> Path:
    dirs = sorted(p for p in DATASETS.iterdir() if (p / "manifest.json").exists())
    if not dirs:
        raise SystemExit("No hay datasets en data/dataset/. Ejecuta antes pipeline.scrape y pipeline.build_dataset.")
    return dirs[-1]


def load(conn: psycopg.Connection, dataset: Path) -> dict:
    report: dict[str, dict[str, int]] = {}
    with conn.transaction(), conn.cursor() as cur:
        cur.execute("SET LOCAL search_path = public, extensions")
        for kind, cols in STAGING.items():
            cur.execute(f"CREATE TEMP TABLE stg_{kind} ({cols}) ON COMMIT DROP")
            path = dataset / f"{kind}.csv"
            if not path.exists() and kind in OPTIONAL:
                continue  # dataset anterior a SCRUM-128: no se tocan las capacidades
            with path.open("rb") as fh:
                with cur.copy(f"COPY stg_{kind} FROM STDIN WITH (FORMAT csv, HEADER true)") as copy:
                    while chunk := fh.read(1 << 16):
                        copy.write(chunk)
            cur.execute(f"SELECT count(*) FROM stg_{kind}")
            n_input = cur.fetchone()[0]
            cur.execute(UPSERTS[kind])
            cur.execute(f"SELECT count(*) FROM {TABLES[kind]}")
            report[kind] = {"en_dataset": n_input, "total_en_bd": cur.fetchone()[0]}
            if kind == "groups":
                cur.execute("SELECT count(*) FROM research_group WHERE NOT active")
                report[kind]["inactivos_en_bd"] = cur.fetchone()[0]
                cur.execute(UNITS_SQL)
                cur.execute("SELECT count(*) FROM organizational_unit")
                report["units"] = {"total_en_bd": cur.fetchone()[0]}
                report["units"].update(load_units(cur))
            if kind == "lines":
                cur.execute("SELECT DISTINCT university_code FROM stg_lines")
                codes = [r[0] for r in cur.fetchall()]
                report[kind]["keywords_actualizadas"] = update_keywords(cur, codes)
    return report


def main(argv: list[str] | None = None) -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--date", help="carpeta de data/dataset/ (por defecto, la más reciente)")
    ap.add_argument("--database-url", default=os.environ.get("DATABASE_URL"))
    args = ap.parse_args(argv)
    if not args.database_url:
        raise SystemExit("Falta DATABASE_URL")
    dataset = DATASETS / args.date if args.date else latest_dataset()
    with psycopg.connect(args.database_url) as conn:
        report = load(conn, dataset)
    print(f"Dataset: {dataset.relative_to(ROOT)}")
    print(json.dumps(report, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
