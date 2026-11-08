"""Ejecuta el benchmark de consultas (SCRUM-75) contra la búsqueda y calcula Precision@5, Precision@10
y MRR (SCRUM-76). Un solo comando:

    uv run python -m evaluation.run [--database-url URL] [--out docs/evaluacion/resultados.md]

Por defecto usa DATABASE_URL (variable de entorno o `.env`). La relevancia es binaria con dos umbrales:
`≥1` (relevante o muy relevante) y `=2` (solo muy relevante). Criterios en docs/evaluacion/benchmark.md.
"""

from __future__ import annotations

import argparse
import json
import os
from collections.abc import Callable
from datetime import date
from pathlib import Path

from .metrics import max_precision_at_k, precision_at_k, reciprocal_rank, summarize

ROOT = Path(__file__).resolve().parents[1]
BENCHMARK = Path(__file__).with_name("benchmark.json")
DEPTH = 50  # profundidad del ranking que se pide al buscador (para MRR)
METRICS = ("p@5", "p@10", "mrr")

GroupKey = tuple[str, str]  # (university_code, external_id): estable entre recargas, a diferencia del id
Searcher = Callable[[str], list[GroupKey]]

LEXICAL_SQL = """
SELECT s.university_code, g.external_id
FROM search_lexical(%(q)s, NULL, NULL, %(limit)s, 0) s
JOIN research_group g ON g.id = s.group_id
ORDER BY s.score DESC, s.group_name
"""


def load_benchmark(path: Path = BENCHMARK) -> dict:
    data = json.loads(path.read_text(encoding="utf-8"))
    for q in data["queries"]:
        keys = [(r["university_code"], r["external_id"]) for r in q["relevant"]]
        if len(keys) != len(set(keys)):
            raise ValueError(f"{q['id']}: grupo relevante duplicado")
        if any(r["grade"] not in (1, 2) for r in q["relevant"]):
            raise ValueError(f"{q['id']}: grade debe ser 1 o 2")
    return data


def lexical_searcher(conn) -> Searcher:
    def search(q: str) -> list[GroupKey]:
        return [tuple(r) for r in conn.execute(LEXICAL_SQL, {"q": q, "limit": DEPTH}).fetchall()]

    return search


def evaluate(benchmark: dict, search: Searcher) -> dict:
    """Devuelve, para cada umbral de relevancia, las métricas por consulta y la media."""
    rankings = {q["id"]: search(q["query"]) for q in benchmark["queries"]}
    out: dict = {"rankings": rankings, "thresholds": {}}
    for threshold in (1, 2):
        rows = []
        for q in benchmark["queries"]:
            rel = {(r["university_code"], r["external_id"]) for r in q["relevant"] if r["grade"] >= threshold}
            ranked = rankings[q["id"]]
            first = next((i for i, k in enumerate(ranked, 1) if k in rel), None)
            rows.append(
                {
                    "id": q["id"],
                    "topic": q["topic"],
                    "n_relevant": len(rel),
                    "p@5": precision_at_k(ranked, rel, 5),
                    "p@10": precision_at_k(ranked, rel, 10),
                    "mrr": reciprocal_rank(ranked, rel),
                    "max_p@5": max_precision_at_k(len(rel), 5),
                    "max_p@10": max_precision_at_k(len(rel), 10),
                    "first_relevant_rank": first,
                }
            )
        scored = [r for r in rows if r["n_relevant"]]  # sin juicios positivos la consulta no es evaluable
        out["thresholds"][threshold] = {"per_query": rows, "mean": summarize(scored, METRICS), "n_queries": len(scored)}
    return out


def render(benchmark: dict, result: dict, system: str) -> str:
    t = [
        f"# Resultados del benchmark — {system} ({date.today().isoformat()})",
        "",
        f"Benchmark `evaluation/benchmark.json` v{benchmark['version']} (dataset {benchmark['dataset']}), "
        f"{len(benchmark['queries'])} consultas. Generado con `uv run python -m evaluation.run`.",
        "",
    ]
    for threshold, label in ((1, "relevancia ≥ 1 (relevante o muy relevante)"), (2, "relevancia = 2 (muy relevante)")):
        r = result["thresholds"][threshold]
        m = r["mean"]
        t += [
            f"## {label}",
            "",
            f"**Media sobre {r['n_queries']} consultas:** P@5 = {m['p@5']:.3f} · P@10 = {m['p@10']:.3f} · "
            f"MRR = {m['mrr']:.3f}",
            "",
            "| Consulta | Tema | Relevantes | P@5 (máx.) | P@10 (máx.) | RR | 1.er relevante |",
            "|---|---|---|---|---|---|---|",
        ]
        for q in r["per_query"]:
            first = q["first_relevant_rank"] or f"> {DEPTH}"
            t.append(
                f"| {q['id']} | {q['topic']} | {q['n_relevant']} | {q['p@5']:.2f} ({q['max_p@5']:.2f}) | "
                f"{q['p@10']:.2f} ({q['max_p@10']:.2f}) | {q['mrr']:.2f} | {first} |"
            )
        t.append("")
    t += [
        "«máx.» es el techo de P@k para esa consulta: con menos de k grupos relevantes en el benchmark, "
        "P@k no puede llegar a 1.",
        "",
    ]
    return "\n".join(t)


def main(argv: list[str] | None = None) -> None:
    import psycopg

    from backend.app.config import get_settings

    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--database-url", default=os.environ.get("DATABASE_URL") or get_settings().database_url)
    ap.add_argument("--out", type=Path, help="escribe el informe Markdown en esta ruta")
    ap.add_argument("--json", type=Path, help="escribe también los resultados en JSON")
    args = ap.parse_args(argv)
    if not args.database_url:
        ap.error("falta DATABASE_URL")

    benchmark = load_benchmark()
    with psycopg.connect(args.database_url) as conn:
        result = evaluate(benchmark, lexical_searcher(conn))
    report = render(benchmark, result, "búsqueda léxica")
    print(report)
    if args.out:
        args.out.parent.mkdir(parents=True, exist_ok=True)
        args.out.write_text(report, encoding="utf-8")
    if args.json:
        payload = {**result, "rankings": {k: [list(x) for x in v] for k, v in result["rankings"].items()}}
        args.json.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")


if __name__ == "__main__":
    main()
