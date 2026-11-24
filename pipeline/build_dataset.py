"""Construye el dataset versionado a partir del scraping crudo (SCRUM-35 paso 2 + SCRUM-38).

    data/raw/<fecha>/*.jsonl  ->  limpieza + idioma  ->  data/dataset/<fecha>/*.csv + manifest.json

Ficheros (UTF-8, separador coma, cabecera):
  universities.csv  groups.csv  lines.csv  researchers.csv  memberships.csv  capabilities.csv (SCRUM-128)

    uv run python -m pipeline.build_dataset --date 2026-11-07
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
import shutil
from collections import Counter
from pathlib import Path

from connectors.models import GroupRecord

from .clean import clean_text, detect_language, has_html, normalize_person_name, pretty_name

ROOT = Path(__file__).resolve().parents[1]

COLUMNS = {
    "groups": [
        "university_code", "external_id", "name", "acronym", "group_type", "description", "area",
        "parent_unit", "website", "language", "official_url", "source_url", "retrieved_at",
    ],
    "lines": [
        "university_code", "group_external_id", "external_id", "name", "description", "category",
        "language", "source_url", "retrieved_at",
    ],
    "researchers": [
        "university_code", "researcher_key", "external_id", "full_name", "normalized_name", "position",
        "profile_url", "source_url", "retrieved_at",
    ],
    "memberships": ["university_code", "group_external_id", "researcher_key", "role", "source_url", "retrieved_at"],
    "capabilities": [
        "university_code", "group_external_id", "name", "description", "kind", "source_url", "retrieved_at",
    ],
}  # fmt: skip


def _s(v) -> str | None:
    return None if v is None else str(v)


def build(date: str, raw_dir: Path | None = None, out_dir: Path | None = None) -> dict:
    raw_dir = raw_dir or ROOT / "data" / "raw" / date
    out_dir = out_dir or ROOT / "data" / "dataset" / date
    out_dir.mkdir(parents=True, exist_ok=True)

    rows: dict[str, list[dict]] = {k: [] for k in COLUMNS}
    researchers: dict[tuple[str, str], dict] = {}
    langs: Counter = Counter()

    for path in sorted(raw_dir.glob("*.jsonl")):
        for raw in path.read_text(encoding="utf-8").splitlines():
            g = GroupRecord.model_validate_json(raw)
            ts = g.retrieved_at.isoformat()
            desc = clean_text(g.description)
            line_rows = []
            for line in g.lines:
                name = clean_text(line.name)
                if not name:
                    continue
                ldesc = clean_text(line.description)
                line_rows.append(
                    {
                        "university_code": g.university_code,
                        "group_external_id": g.external_id,
                        "external_id": line.external_id,
                        "name": name,
                        "description": ldesc,
                        "category": clean_text(line.category),
                        "language": detect_language(" ".join(filter(None, [name, ldesc]))),
                        "source_url": str(g.source_url),
                        "retrieved_at": ts,
                    }
                )
            # Idioma del grupo: descripción; si no hay, el conjunto de sus líneas
            group_lang = detect_language(desc) or detect_language(
                " ".join(" ".join(filter(None, [r["name"], r["description"]])) for r in line_rows)
            )
            for r in line_rows:
                r["language"] = r["language"] or group_lang  # líneas cortas heredan el idioma del grupo
                langs[r["language"]] += 1
            rows["lines"].extend(line_rows)

            rows["groups"].append(
                {
                    "university_code": g.university_code,
                    "external_id": g.external_id,
                    "name": clean_text(g.name),
                    "acronym": clean_text(g.acronym),
                    "group_type": g.group_type,
                    "description": desc,
                    "area": clean_text(g.area),
                    "parent_unit": clean_text(g.parent_unit),
                    "website": _s(g.website),
                    "language": group_lang,
                    "official_url": str(g.official_url),
                    "source_url": str(g.source_url),
                    "retrieved_at": ts,
                }
            )

            # SCRUM-128: capacidades; sin ficha propia heredan la URL de la ficha del grupo (regla 6).
            seen_caps: set[str] = set()
            for c in g.capabilities:
                name = clean_text(c.name)
                if not name or name in seen_caps:
                    continue
                seen_caps.add(name)
                rows["capabilities"].append(
                    {
                        "university_code": g.university_code,
                        "group_external_id": g.external_id,
                        "name": name,
                        "description": clean_text(c.description),
                        "kind": c.kind,
                        "source_url": str(c.source_url or g.source_url),
                        "retrieved_at": ts,
                    }
                )

            for p in g.researchers:
                full_name = pretty_name(p.full_name)
                norm = normalize_person_name(full_name)
                key = p.external_id or norm
                researchers.setdefault(
                    (g.university_code, key),
                    {
                        "university_code": g.university_code,
                        "researcher_key": key,
                        "external_id": p.external_id,
                        "full_name": full_name,
                        "normalized_name": norm,
                        "position": clean_text(p.position),
                        "profile_url": _s(p.profile_url),
                        "source_url": str(p.source_url or g.source_url),
                        "retrieved_at": ts,
                    },
                )
                rows["memberships"].append(
                    {
                        "university_code": g.university_code,
                        "group_external_id": g.external_id,
                        "researcher_key": key,
                        "role": p.role,
                        "source_url": str(p.source_url or g.source_url),
                        "retrieved_at": ts,
                    }
                )

    rows["researchers"] = list(researchers.values())

    # Claves naturales únicas: si una fuente repite un id, se para aquí y no en la carga.
    dup_groups = Counter((r["university_code"], r["external_id"]) for r in rows["groups"])
    dup_lines = Counter((r["university_code"], r["group_external_id"], r["name"]) for r in rows["lines"])
    dups = [k for k, n in (dup_groups + dup_lines).items() if n > 1]
    if dups:
        raise ValueError(f"Claves duplicadas en el dataset: {dups[:10]}")

    # Comprobación SCRUM-38: ningún texto con HTML residual
    html_left = sum(
        1 for kind in ("groups", "lines") for r in rows[kind] for f in ("name", "description") if has_html(r[f])
    )

    shutil.copy(ROOT / "data" / "universities.csv", out_dir / "universities.csv")
    checksums = {"universities.csv": hashlib.sha256((out_dir / "universities.csv").read_bytes()).hexdigest()}
    for kind, cols in COLUMNS.items():
        path = out_dir / f"{kind}.csv"
        with path.open("w", encoding="utf-8", newline="") as fh:
            w = csv.DictWriter(fh, fieldnames=cols)
            w.writeheader()
            w.writerows(rows[kind])
        checksums[path.name] = hashlib.sha256(path.read_bytes()).hexdigest()

    sm = raw_dir / "scrape_manifest.json"
    scrape_manifest = json.loads(sm.read_text()) if sm.exists() else None
    manifest = {
        "dataset_date": date,
        "counts": {k: len(v) for k, v in rows.items()},
        "counts_by_university": {
            code: {k: sum(1 for r in v if r["university_code"] == code) for k, v in rows.items()}
            for code in sorted({r["university_code"] for r in rows["groups"]})
        },
        "line_languages": {str(k): v for k, v in langs.most_common()},
        "records_with_html": html_left,
        "scrape": scrape_manifest,
        "sha256": checksums,
    }
    (out_dir / "manifest.json").write_text(json.dumps(manifest, indent=2, ensure_ascii=False) + "\n")
    return manifest


def main(argv: list[str] | None = None) -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--date", required=True, help="carpeta de data/raw/ a procesar")
    m = build(ap.parse_args(argv).date)
    print(json.dumps({k: m[k] for k in ("counts", "counts_by_university", "line_languages", "records_with_html")},
                     indent=2, ensure_ascii=False))  # fmt: skip


if __name__ == "__main__":
    main()
