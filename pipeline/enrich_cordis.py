"""Proyectos europeos desde CORDIS: Horizon Europe y H2020 (SCRUM-105).

    uv run python -m pipeline.enrich_cordis [--date 2026-11-07] [--universities UPV,UV] [--cordis-dir DIR]
                                             [--threshold 0.84] [--no-link]

Sigue el contrato de datos (docs/desarrollo/contrato-datos.md, regla 8):
modelo Pydantic -> CSV versionado en data/dataset/<fecha>/projects*.csv -> upsert en pipeline.cordis_load.

1. Descarga (o reutiliza en data/cache/cordis/) los zips abiertos de CORDIS de cada programa.
2. Filtra en organization.csv las participaciones de las universidades del catálogo (PIC o nombre exacto).
3. Toma de project.csv esos proyectos (título, sigla, objetivo, fechas, coste total, esquema).
4. Vincula cada participación con un grupo de esa universidad por similitud semántica (pipeline.cordis_link).

Ficheros que escribe (en la carpeta del dataset):
  projects.csv                 una fila por proyecto (clave natural: source + external_id)
  projects_universities.csv    universidad <-> proyecto con su rol (trazabilidad; también la usa el loader)
  projects_groups.csv          grupo <-> proyecto aceptados (score, método)
  projects_candidates.csv      top-3 de grupos por participación con su coseno (auditoría del umbral)
  projects_manifest.json       recuentos por universidad y programa, parámetros y checksums
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
from collections import Counter
from collections.abc import Callable
from datetime import UTC, datetime
from pathlib import Path

from . import cordis_link, cordis_source
from .cordis_link import GroupLink
from .cordis_source import Participation, ProjectRecord

ROOT = Path(__file__).resolve().parents[1]
DATASETS = ROOT / "data" / "dataset"
CACHE = ROOT / "data" / "cache" / "cordis"

COLUMNS = {
    "projects": list(ProjectRecord.model_fields),
    "projects_universities": list(Participation.model_fields),
    "projects_groups": list(GroupLink.model_fields),
    "projects_candidates": [
        "university_code",
        "external_id",
        "rank",
        "group_external_id",
        "cosine",
        "score",
        "accepted",
    ],
}


def _read(path: Path) -> list[dict]:
    if not path.exists():
        return []
    with path.open(encoding="utf-8") as fh:
        return list(csv.DictReader(fh))


def latest_dataset() -> Path:
    dirs = sorted(p for p in DATASETS.iterdir() if (p / "manifest.json").exists())
    if not dirs:
        raise SystemExit("No hay datasets en data/dataset/.")
    return dirs[-1]


def default_embed() -> cordis_link.EmbedFn:
    from backend.app.embeddings import Embedder

    model = Embedder(variant="quantized")
    return lambda texts: model.encode(texts, kind="passage")


def enrich(
    dataset: Path,
    sources: dict[str, Path],
    *,
    embed: cordis_link.EmbedFn | None = None,
    universities: set[str] | None = None,
    threshold: float = cordis_link.THRESHOLD,
    min_cosine: float = cordis_link.MIN_COSINE,
    out_dir: Path | None = None,
    now: datetime | None = None,
    log: Callable[[str], None] = print,
) -> dict:
    """`sources`: {programa: zip o carpeta extraída con project.csv y organization.csv}. `embed=None` no vincula."""
    now = now or datetime.now(UTC)
    out_dir = out_dir or dataset
    # Catálogo completo (data/universities.csv) + el del dataset: hay universidades sin grupos todavía.
    catalog = list({u["code"]: u for u in [*_read(ROOT / "data" / "universities.csv"),
                                            *_read(dataset / "universities.csv")]}.values())  # fmt: skip
    names = {cordis_source.norm_name(u["name"]): u["code"] for u in catalog}
    univs = {u["code"] for u in catalog if not universities or u["code"] in universities}

    parts: list[Participation] = []
    projects: dict[str, ProjectRecord] = {}
    for fp, src in sources.items():
        ps = cordis_source.parse_participations(cordis_source.read_csv(src, "organization.csv"), names, univs)
        wanted = {p.external_id for p in ps}
        n = 0
        for row in cordis_source.read_csv(src, "project.csv"):
            if row.get("id", "").strip() in wanted and (rec := cordis_source.parse_project(row, now)):
                projects.setdefault(rec.external_id, rec)
                n += 1
        log(f"{fp}: {len(ps)} participaciones, {n} proyectos")
        parts.extend(ps)
    parts = [p for p in parts if p.external_id in projects]
    # El mismo grant no aparece en dos programas, pero por si acaso: una participación por (universidad, id).
    parts = list({(p.university_code, p.external_id): p for p in parts}.values())

    links: list[GroupLink] = []
    audit: list[dict] = []
    if embed is not None:
        groups = [g for g in _read(dataset / "groups.csv") if g["university_code"] in univs]
        texts = cordis_link.group_texts(groups, _read(dataset / "lines.csv"))
        links, audit = cordis_link.link(
            [p.model_dump() for p in parts],
            {k: v.model_dump(mode="json") for k, v in projects.items()},
            texts,
            embed,
            threshold=threshold,
            min_cosine=min_cosine,
        )

    rows = {
        "projects": [p.model_dump(mode="json") for p in sorted(projects.values(), key=lambda p: p.external_id)],
        "projects_universities": [
            p.model_dump(mode="json") for p in sorted(parts, key=lambda p: (p.university_code, p.external_id))
        ],
        "projects_groups": [x.model_dump(mode="json") for x in links],
        "projects_candidates": audit,
    }
    out_dir.mkdir(parents=True, exist_ok=True)
    checksums = {}
    for kind, cols in COLUMNS.items():
        path = out_dir / f"{kind}.csv"
        with path.open("w", encoding="utf-8", newline="") as fh:
            w = csv.DictWriter(fh, fieldnames=cols)
            w.writeheader()
            w.writerows(rows[kind])
        checksums[path.name] = hashlib.sha256(path.read_bytes()).hexdigest()

    by_univ = {}
    linked = Counter(x.university_code for x in links)
    for code in sorted({p.university_code for p in parts}):
        mine = [p for p in parts if p.university_code == code]
        by_univ[code] = {
            "projects": len(mine),
            "coordinator": sum(p.role == "coordinator" for p in mine),
            "by_programme": dict(Counter(projects[p.external_id].programme for p in mine)),
            "linked_to_group": linked[code],
        }
    manifest = {
        "source": "cordis",
        "generated_at": now.isoformat(),
        "sources": {fp: cordis_source.FRAMEWORKS.get(fp, str(src)) for fp, src in sources.items()},
        "link": {
            "method": "semantic",
            "model": "multilingual-e5-small",
            "threshold": threshold,
            "margin": cordis_link.MARGIN,
            "min_cosine": min_cosine,
            "enabled": embed is not None,
        },  # fmt: skip
        "by_university": by_univ,
        "counts": {k: len(v) for k, v in rows.items()},
        "sha256": checksums,
    }
    (out_dir / "projects_manifest.json").write_text(json.dumps(manifest, indent=2, ensure_ascii=False) + "\n")
    return manifest


def main(argv: list[str] | None = None) -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--date", help="carpeta de data/dataset/ (por defecto, la más reciente)")
    ap.add_argument("--universities", help="códigos separados por comas (p. ej. UPV,UV)")
    ap.add_argument("--programmes", default="HORIZON,H2020", help="programas CORDIS (HORIZON,H2020)")
    ap.add_argument("--cordis-dir", help=f"carpeta con los zips ya descargados (por defecto {CACHE.relative_to(ROOT)})")
    ap.add_argument("--threshold", type=float, default=cordis_link.THRESHOLD)
    ap.add_argument("--no-link", action="store_true", help="no vincula con grupos (no necesita el modelo)")
    ap.add_argument("--out-dir", help="carpeta de salida (por defecto, la del dataset)")
    args = ap.parse_args(argv)
    dataset = DATASETS / args.date if args.date else latest_dataset()
    cache = Path(args.cordis_dir) if args.cordis_dir else CACHE
    sources = {fp: cordis_source.download(fp, cache) for fp in (x.strip().upper() for x in args.programmes.split(","))}
    univs = {u.strip().upper() for u in args.universities.split(",")} if args.universities else None
    m = enrich(dataset, sources, embed=None if args.no_link else default_embed(), universities=univs,
               threshold=args.threshold, out_dir=Path(args.out_dir) if args.out_dir else None)  # fmt: skip
    print(json.dumps({k: v for k, v in m.items() if k != "sha256"}, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
