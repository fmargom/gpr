"""Informe de calidad y cobertura por universidad (SCRUM-40).

    uv run python -m pipeline.quality --date 2026-11-07 [--check-urls 10]

Mide, por universidad: cobertura de descripción, líneas e investigadores; idioma detectado;
validez y trazabilidad de URLs (formato, dominio esperado, `retrieved_at`) y, opcionalmente,
comprueba que una muestra de URLs oficiales responde (respetando robots.txt y rate limit).
Escribe `docs/calidad/informe-calidad-<fecha>.md`.
"""

from __future__ import annotations

import argparse
import csv
import random
from collections import Counter, defaultdict
from pathlib import Path
from statistics import mean, median
from urllib.parse import urlsplit

from connectors.http import PoliteClient

from .clean import normalize_person_name

ROOT = Path(__file__).resolve().parents[1]

EXPECTED_DOMAINS = {
    "UPV": ("aplicat.upv.es",),
    "UV": ("www.uv.es",),
    "UC3M": ("www.uc3m.es", "researchportal.uc3m.es"),
    "UGR": ("ofertaimasd.ugr.es",),
    "UPM": ("www.upm.es",),
    "UA": ("cvnet.cpd.ua.es",),
    "UAH": ("portalcientifico.uah.es",),
    "UBU": ("investigacion.ubu.es",),
    "ULE": ("portalcientifico.unileon.es",),
    "UNIRIOJA": ("investigacion.unirioja.es",),
}


def _read(path: Path) -> list[dict]:
    with path.open(encoding="utf-8", newline="") as fh:
        return [{k: (v or None) for k, v in row.items()} for row in csv.DictReader(fh)]


def pct(n: int, d: int) -> str:
    return f"{100 * n / d:.0f} %" if d else "n/a"


def compute(dataset: Path) -> dict:
    groups = _read(dataset / "groups.csv")
    lines = _read(dataset / "lines.csv")
    members = _read(dataset / "memberships.csv")
    researchers = _read(dataset / "researchers.csv")

    lines_by_group = Counter((r["university_code"], r["group_external_id"]) for r in lines)
    members_by_group = Counter((r["university_code"], r["group_external_id"]) for r in members)
    directors = {(r["university_code"], r["group_external_id"]) for r in members if r["role"] == "director"}
    people_names = {(r["university_code"], r["researcher_key"]): r["normalized_name"] for r in researchers}
    names_by_group: dict[tuple[str, str], set[str]] = defaultdict(set)
    for r in members:
        names_by_group[(r["university_code"], r["group_external_id"])].add(
            people_names.get((r["university_code"], r["researcher_key"]), "")
        )

    out: dict[str, dict] = {}
    for code in sorted({g["university_code"] for g in groups}):
        gs = [g for g in groups if g["university_code"] == code]
        ls = [r for r in lines if r["university_code"] == code]
        keys = [(code, g["external_id"]) for g in gs]
        n_lines = [lines_by_group[k] for k in keys]
        bad_urls = [
            g["external_id"]
            for g in gs
            for field in ("official_url", "source_url")
            if not g[field] or urlsplit(g[field]).netloc not in EXPECTED_DOMAINS.get(code, (urlsplit(g[field]).netloc,))
        ]
        out[code] = {
            "groups": len(gs),
            "lines": len(ls),
            "researchers": sum(1 for r in researchers if r["university_code"] == code),
            "memberships": sum(1 for r in members if r["university_code"] == code),
            "group_types": Counter(g["group_type"] for g in gs),
            "with_description": sum(1 for g in gs if g["description"]),
            "with_lines": sum(1 for n in n_lines if n),
            "with_researchers": sum(1 for k in keys if members_by_group[k]),
            "with_director": sum(1 for k in keys if k in directors),
            "lines_per_group_mean": mean(n_lines) if n_lines else 0,
            "lines_per_group_median": median(n_lines) if n_lines else 0,
            "lines_per_group_max": max(n_lines) if n_lines else 0,
            "lines_with_description": sum(1 for r in ls if r["description"]),
            "group_lang": Counter(g["language"] or "desconocido" for g in gs),
            "line_lang": Counter(r["language"] or "desconocido" for r in ls),
            "bad_urls": bad_urls,
            "missing_retrieved_at": sum(1 for g in gs if not g["retrieved_at"])
            + sum(1 for r in ls if not r["retrieved_at"]),
            # Señal de error de parseo: el "nombre del grupo" coincide con el de uno de sus investigadores
            "name_is_a_person": [
                g["name"]
                for g, k in zip(gs, keys, strict=True)
                if normalize_person_name(g["name"]) in names_by_group[k]
            ],
            "groups_without_lines": [g["name"] for g, n in zip(gs, n_lines, strict=True) if not n],
            "official_urls": [g["official_url"] for g in gs],
        }
    return out


def check_urls(stats: dict, sample: int, seed: int = 42) -> dict[str, tuple[int, list[str]]]:
    rng = random.Random(seed)
    results: dict[str, tuple[int, list[str]]] = {}
    with PoliteClient() as client:
        for code, s in stats.items():
            urls = rng.sample(s["official_urls"], min(sample, len(s["official_urls"])))
            failed = []
            for u in urls:
                try:
                    client.get_html(u)
                except Exception as exc:  # 4xx/5xx, red, robots
                    failed.append(f"{u} ({type(exc).__name__})")
            results[code] = (len(urls), failed)
    return results


def render(date: str, stats: dict, url_checks: dict | None) -> str:
    codes = list(stats)
    row = lambda label, f: f"| {label} | " + " | ".join(f(stats[c]) for c in codes) + " |"  # noqa: E731
    t = [
        f"# Informe de calidad y cobertura — dataset {date} (SCRUM-40)",
        "",
        f"Generado con `uv run python -m pipeline.quality --date {date}` a partir de `data/dataset/{date}/`.",
        "",
        "## Cobertura por universidad",
        "",
        "| Métrica | " + " | ".join(codes) + " |",
        "|---|" + "---|" * len(codes),
        row("Grupos", lambda s: str(s["groups"])),
        row("Tipos de grupo", lambda s: ", ".join(f"{k} {v}" for k, v in s["group_types"].most_common())),
        row("Líneas", lambda s: str(s["lines"])),
        row("Investigadores (únicos)", lambda s: str(s["researchers"])),
        row("Pertenencias grupo–investigador", lambda s: str(s["memberships"])),
        row("Grupos con descripción", lambda s: pct(s["with_description"], s["groups"])),
        row("Grupos con ≥ 1 línea", lambda s: pct(s["with_lines"], s["groups"])),
        row("Grupos con investigadores", lambda s: pct(s["with_researchers"], s["groups"])),
        row("Grupos con director identificado", lambda s: pct(s["with_director"], s["groups"])),
        row(
            "Líneas por grupo (media / mediana / máx.)",
            lambda s: f"{s['lines_per_group_mean']:.1f} / {s['lines_per_group_median']:g} / {s['lines_per_group_max']}",
        ),
        row("Líneas con descripción", lambda s: pct(s["lines_with_description"], s["lines"])),
        row("Idioma de grupos", lambda s: ", ".join(f"{k} {v}" for k, v in s["group_lang"].most_common())),
        row("Idioma de líneas", lambda s: ", ".join(f"{k} {v}" for k, v in s["line_lang"].most_common())),
        "",
        "## Trazabilidad y URLs",
        "",
        "| Comprobación | " + " | ".join(codes) + " |",
        "|---|" + "---|" * len(codes),
        row("URLs oficial/fuente con formato o dominio incorrecto", lambda s: str(len(s["bad_urls"]))),
        row("Registros sin `retrieved_at`", lambda s: str(s["missing_retrieved_at"])),
        row("Grupos cuyo nombre es el de un investigador (error de parseo)", lambda s: str(len(s["name_is_a_person"]))),
    ]
    if url_checks:
        t.append(
            "| Muestra de URLs oficiales que responden (HTTP 2xx) | "
            + " | ".join(f"{n - len(f)}/{n}" for n, f in (url_checks[c] for c in codes))
            + " |"
        )
        failed = [x for c in codes for x in url_checks[c][1]]
        if failed:
            t += ["", "URLs de la muestra que fallaron:", ""] + [f"- {x}" for x in failed]
    issues = defaultdict(list)
    for c in codes:
        s = stats[c]
        if s["groups_without_lines"]:
            issues[c].append(
                f"{len(s['groups_without_lines'])} grupos sin líneas: " + "; ".join(s["groups_without_lines"][:10])
            )
        if s["name_is_a_person"]:
            issues[c].append(
                f"{len(s['name_is_a_person'])} grupos cuyo nombre es el de un investigador: "
                + "; ".join(s["name_is_a_person"][:10])
            )
        if s["bad_urls"]:
            issues[c].append(f"URLs incorrectas en: {', '.join(s['bad_urls'][:10])}")
    t += ["", "## Problemas detectados", ""]
    t += [f"- **{c}:** {msg}" for c in codes for msg in issues[c]] or ["- Ninguno."]
    return "\n".join(t) + "\n"


def main(argv: list[str] | None = None) -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--date", required=True)
    ap.add_argument("--check-urls", type=int, default=0, help="nº de URLs oficiales a comprobar por universidad")
    args = ap.parse_args(argv)
    stats = compute(ROOT / "data" / "dataset" / args.date)
    checks = check_urls(stats, args.check_urls) if args.check_urls else None
    out = ROOT / "docs" / "calidad" / f"informe-calidad-{args.date}.md"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(render(args.date, stats, checks), encoding="utf-8")
    print(out.read_text(encoding="utf-8"))


if __name__ == "__main__":
    main()
