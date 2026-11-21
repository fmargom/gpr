"""Detección de duplicados y de líneas sin texto útil (SCRUM-39).

    uv run python -m pipeline.dedupe                 # solo informa (no escribe)
    uv run python -m pipeline.dedupe --apply         # marca los registros en la base de datos
    uv run python -m pipeline.dedupe --apply --out docs/calidad/duplicados-2026-11-15.md

Los registros afectados se **marcan**, no se borran ni se fusionan: así la carga (`pipeline.load`) sigue siendo
idempotente y la decisión se puede revisar. Reglas (documentadas en docs/calidad/deduplicacion.md):

| Regla | Qué detecta | Marca |
|---|---|---|
| G1 | Grupos de la misma universidad con el mismo nombre normalizado o la misma ficha oficial | `research_group.duplicate_of` |
| G2 | Grupos con el mismo nombre en universidades distintas | solo informe (pueden ser grupos distintos) |
| R1 | Investigadores con el mismo ORCID | `researcher.duplicate_of` |
| R2 | Investigadores de la misma universidad con las mismas palabras en el nombre, en otro orden | `researcher.duplicate_of` |
| R3 | Lo mismo entre universidades distintas | solo informe (riesgo de homónimos, R-07) |
| L1 | Líneas sin texto útil: el nombre no tiene al menos 3 letras | `quality_flags` += `empty` |
| L2 | Descripción de relleno («Més informació», «La descripció detallada… es troba inclosa en…») | += `placeholder_description` |
| L3 | La misma descripción repetida en varias líneas del mismo grupo | += `repeated_description` |

El registro que se conserva (canónico) es el que tiene identificador externo y, a igualdad, el de `id` más bajo.
Efecto de las marcas: las líneas `empty` y los grupos duplicados no entran en la búsqueda semántica; con
`placeholder_description` y `repeated_description` el embedding de la línea usa solo su nombre (SCRUM-44).
"""

from __future__ import annotations

import argparse
import os
import re
from datetime import date
from pathlib import Path

import psycopg
from psycopg.rows import dict_row

from .clean import normalize_person_name

ROOT = Path(__file__).resolve().parents[1]

PLACEHOLDER_RE = re.compile(
    r"^\s*(m[eé]s informaci[oó]|m[aá]s informaci[oó]n|more information|"
    r"la descripci[oó] detallada del contingut d'aquesta l[ií]nia .* es troba inclosa en .*|"
    r"la descripci[oó]n detallada del contenido de esta l[ií]nea .* se encuentra incluida en .*)\.?\s*$",
    re.IGNORECASE | re.DOTALL,
)


def name_key(name: str) -> str:
    """Clave independiente del orden: 'García Osma, Beatriz' y 'Beatriz García Osma' -> 'beatriz garcia osma'."""
    return " ".join(sorted(normalize_person_name(name).replace(",", " ").split()))


def is_empty_line(name: str | None) -> bool:
    return sum(1 for c in (name or "") if c.isalpha()) < 3


def is_placeholder(description: str | None) -> bool:
    return bool(description) and bool(PLACEHOLDER_RE.match(description))


def _canonical(rows: list[dict]) -> dict:
    return min(rows, key=lambda r: (r.get("external_id") is None, r["id"]))


def find(conn: psycopg.Connection) -> dict:
    """Aplica las reglas y devuelve los hallazgos (no escribe nada)."""
    cur = conn.cursor(row_factory=dict_row)
    cur.execute("SET search_path = public, extensions")
    groups = cur.execute(
        """SELECT g.id, g.external_id, g.name, g.official_url, u.code AS university,
                  lower(f_unaccent(g.name)) AS key
           FROM research_group g JOIN university u ON u.id = g.university_id"""
    ).fetchall()
    researchers = cur.execute(
        """SELECT r.id, r.external_id, r.full_name, r.orcid, r.position, u.code AS university
           FROM researcher r JOIN university u ON u.id = r.university_id"""
    ).fetchall()
    lines = cur.execute(
        """SELECT l.id, l.group_id, l.name, l.description, g.name AS group_name, u.code AS university
           FROM research_line l JOIN research_group g ON g.id = l.group_id
           JOIN university u ON u.id = g.university_id"""
    ).fetchall()

    out: dict = {"counts": {"groups": len(groups), "researchers": len(researchers), "lines": len(lines)}}

    # --- Grupos -----------------------------------------------------------------------------------
    def clusters(rows, key):
        by: dict = {}
        for r in rows:
            k = key(r)
            if k:
                by.setdefault(k, []).append(r)
        return [v for v in by.values() if len(v) > 1]

    g1 = clusters(groups, lambda g: (g["university"], " ".join(re.sub(r"[^a-z0-9]+", " ", g["key"]).split())))
    g1 += [c for c in clusters(groups, lambda g: (g["university"], g["official_url"])) if c not in g1]
    out["G1"] = [{"keep": _canonical(c), "duplicates": [r for r in c if r is not _canonical(c)]} for c in g1]
    out["G2"] = [
        c
        for c in clusters(groups, lambda g: " ".join(re.sub(r"[^a-z0-9]+", " ", g["key"]).split()))
        if len({r["university"] for r in c}) > 1
    ]

    # --- Investigadores ---------------------------------------------------------------------------
    r1 = clusters(researchers, lambda r: r["orcid"])
    r2 = clusters(researchers, lambda r: (r["university"], name_key(r["full_name"])))
    out["R1"] = [{"keep": _canonical(c), "duplicates": [r for r in c if r is not _canonical(c)]} for c in r1]
    out["R2"] = [{"keep": _canonical(c), "duplicates": [r for r in c if r is not _canonical(c)]} for c in r2]
    out["R3"] = [
        c for c in clusters(researchers, lambda r: name_key(r["full_name"])) if len({r["university"] for r in c}) > 1
    ]
    out["orcid_available"] = sum(1 for r in researchers if r["orcid"])

    # --- Líneas -----------------------------------------------------------------------------------
    flags: dict[int, set[str]] = {}
    for line in lines:
        if is_empty_line(line["name"]):
            flags.setdefault(line["id"], set()).add("empty")
        if is_placeholder(line["description"]):
            flags.setdefault(line["id"], set()).add("placeholder_description")
    for c in clusters(
        [x for x in lines if x["description"] and not is_placeholder(x["description"])],
        lambda x: (x["group_id"], " ".join(x["description"].lower().split())),
    ):
        for line in c:
            flags.setdefault(line["id"], set()).add("repeated_description")
    by_id = {x["id"]: x for x in lines}
    out["line_flags"] = {i: sorted(f) for i, f in flags.items()}
    out["lines_by_flag"] = {
        flag: [by_id[i] for i, f in flags.items() if flag in f]
        for flag in ("empty", "placeholder_description", "repeated_description")
    }
    out["same_line_name_other_group"] = len(clusters(lines, lambda x: " ".join(x["name"].lower().split())))
    return out


def apply(conn: psycopg.Connection, found: dict) -> dict:
    """Escribe las marcas. Idempotente: primero limpia las anteriores y luego marca las actuales."""
    with conn.transaction(), conn.cursor() as cur:
        cur.execute("UPDATE research_group SET duplicate_of = NULL WHERE duplicate_of IS NOT NULL")
        cur.execute("UPDATE researcher SET duplicate_of = NULL WHERE duplicate_of IS NOT NULL")
        cur.execute("UPDATE research_line SET quality_flags = '{}' WHERE quality_flags <> '{}'")
        n = {"groups": 0, "researchers": 0, "lines": 0}
        for c in found["G1"]:
            for d in c["duplicates"]:
                cur.execute("UPDATE research_group SET duplicate_of = %s WHERE id = %s", (c["keep"]["id"], d["id"]))
                n["groups"] += 1
        seen: set[int] = set()
        for c in found["R1"] + found["R2"]:
            for d in c["duplicates"]:
                if d["id"] in seen or d["id"] == c["keep"]["id"]:
                    continue
                seen.add(d["id"])
                cur.execute("UPDATE researcher SET duplicate_of = %s WHERE id = %s", (c["keep"]["id"], d["id"]))
                n["researchers"] += 1
        for line_id, flags in found["line_flags"].items():
            cur.execute("UPDATE research_line SET quality_flags = %s WHERE id = %s", (flags, line_id))
            n["lines"] += 1
    return n


def render(found: dict, applied: dict | None) -> str:
    c = found["counts"]
    t = [
        f"# Duplicados y líneas sin texto útil — {date.today().isoformat()} (SCRUM-39)",
        "",
        "Generado con `uv run python -m pipeline.dedupe`. Reglas y criterio: [deduplicacion.md](deduplicacion.md).",
        "",
        f"Registros analizados: {c['groups']} grupos, {c['researchers']} investigadores, {c['lines']} líneas.",
        "",
        "| Regla | Qué detecta | Casos | Tratamiento |",
        "|---|---|---|---|",
        f"| G1 | Grupos duplicados en la misma universidad | {len(found['G1'])} | `duplicate_of` |",
        f"| G2 | Mismo nombre de grupo en universidades distintas | {len(found['G2'])} | Solo informe |",
        f"| R1 | Investigadores con el mismo ORCID ({found['orcid_available']} con ORCID) | {len(found['R1'])} "
        "| `duplicate_of` |",
        f"| R2 | Mismo investigador con el nombre en otro orden (misma universidad) | {len(found['R2'])} "
        "| `duplicate_of` |",
        f"| R3 | Mismo nombre en universidades distintas | {len(found['R3'])} | Solo informe |",
        f"| L1 | Líneas sin texto útil | {len(found['lines_by_flag']['empty'])} | `quality_flags`: `empty` |",
        f"| L2 | Descripción de relleno | {len(found['lines_by_flag']['placeholder_description'])} "
        "| `placeholder_description` |",
        f"| L3 | Descripción repetida dentro del grupo | {len(found['lines_by_flag']['repeated_description'])} "
        "| `repeated_description` |",
        "",
        f"Nombres de línea que se repiten en grupos distintos: {found['same_line_name_other_group']}. No se marcan: "
        "dos grupos pueden trabajar la misma línea («Inteligencia artificial»).",
        "",
    ]
    if applied is not None:
        t += [
            f"**Marcas escritas en la base de datos:** {applied['groups']} grupos, {applied['researchers']} "
            f"investigadores y {applied['lines']} líneas.",
            "",
        ]

    def people(rows):
        return "; ".join(f"«{r['full_name']}» ({r['university']}, id {r['id']})" for r in rows)

    if found["G1"]:
        t += ["## G1 · Grupos duplicados", ""]
        t += [
            f"- Se conserva «{c['keep']['name']}»; duplicados: {[d['name'] for d in c['duplicates']]}"
            for c in found["G1"]
        ]
        t.append("")
    for rule, title in (("R1", "mismo ORCID"), ("R2", "mismo nombre en otro orden, misma universidad")):
        if found[rule]:
            t += [f"## {rule} · Investigadores: {title}", ""]
            t += [f"- Se conserva {people([c['keep']])}; duplicado: {people(c['duplicates'])}" for c in found[rule]]
            t.append("")
    if found["R3"]:
        t += ["## R3 · Mismo nombre en universidades distintas (no se marca)", ""]
        t += [f"- {people(c)}" for c in found["R3"]]
        t.append("")
    for flag, title in (
        ("empty", "L1 · Líneas sin texto útil"),
        ("placeholder_description", "L2 · Descripción de relleno"),
        ("repeated_description", "L3 · Descripción repetida dentro del grupo"),
    ):
        rows = found["lines_by_flag"][flag]
        if rows:
            t += [f"## {title}", ""]
            t += [f"- «{r['name']}» — {r['group_name']} ({r['university']})" for r in rows[:40]]
            t.append("")
    return "\n".join(t)


def main(argv: list[str] | None = None) -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--database-url", default=os.environ.get("DATABASE_URL"))
    ap.add_argument("--apply", action="store_true", help="escribe las marcas en la base de datos")
    ap.add_argument("--out", type=Path, help="escribe el informe Markdown en esta ruta")
    args = ap.parse_args(argv)
    if not args.database_url:
        raise SystemExit("Falta DATABASE_URL")
    with psycopg.connect(args.database_url) as conn:
        found = find(conn)
        applied = apply(conn, found) if args.apply else None
    report = render(found, applied)
    print(report)
    if args.out:
        args.out.parent.mkdir(parents=True, exist_ok=True)
        args.out.write_text(report, encoding="utf-8")


if __name__ == "__main__":
    main()
