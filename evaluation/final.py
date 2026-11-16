"""Evaluación final del sistema completo: recomendaciones y trazabilidad (SCRUM-78).

    uv run python -m evaluation.final [--check-urls] [--out docs/evaluacion/evaluacion-final-<fecha>.md]

Para las consultas del benchmark ejecuta el recomendador tal como lo usa el asistente (conceptos del LLM guardados
en `evaluation/interpretations.json` + semántica + léxica) y mide:

1. **Calidad del top-5**: Precision@5, Precision@10 y MRR, junto a los demás sistemas para comparar.
2. **Trazabilidad**: porcentaje de recomendaciones del top-5 con fuente oficial y con evidencia (líneas que
   la justifican); con `--check-urls`, cuántas de esas URLs responden (respetando robots.txt y el límite de
   peticiones de cada portal).
3. **Duplicados**: grupos repetidos dentro de un mismo top-5 (mismo id, mismo nombre o marcados `duplicate_of`).

La parte de texto del asistente (que no invente entidades) se mide aparte: `evaluation/hallucination.py`.
"""

from __future__ import annotations

import argparse
import os
import re
from datetime import date
from pathlib import Path

from .run import (
    INTERPRETATIONS,
    SYSTEMS,
    Interpreter,
    _ConnPool,
    concepts_searcher,
    evaluate,
    lexical_searcher,
    load_benchmark,
    recommender_searcher,
    semantic_searcher,
)

TOP = 5


def traceability(dict_conn, embedder, interpreter, benchmark: dict) -> dict:
    from backend.app.ranking import rank

    pool = _ConnPool(dict_conn)
    per_query, recs = [], []
    for q in benchmark["queries"]:
        interp = interpreter(q["query"])
        result = rank(pool, embedder, query=q["query"], concepts=interp.concepts, limit=TOP)
        ids = [r.group_id for r in result.results]
        names = [re.sub(r"\W+", " ", r.group_name.casefold()).strip() for r in result.results]
        flagged = dict_conn.execute(
            "SELECT count(*) AS n FROM research_group WHERE id = ANY(%s) AND duplicate_of IS NOT NULL", (ids,)
        ).fetchone()["n"]
        per_query.append(
            {
                "id": q["id"],
                "topic": q["topic"],
                "n": len(ids),
                "duplicates": (len(ids) - len(set(ids))) + (len(names) - len(set(names))) + flagged,
                "top": [f"{r.group_name} ({r.university_code}, {round(100 * r.score)} %)" for r in result.results],
            }
        )
        recs += result.results
    return {
        "per_query": per_query,
        "n": len(recs),
        "with_source": sum(1 for r in recs if r.official_url.startswith("https://") and r.evidence.source_url),
        "with_evidence": sum(1 for r in recs if r.evidence.lines),
        "with_breakdown": sum(1 for r in recs if abs(sum(r.contributions.values()) - r.score) < 1e-3),
        "urls": sorted({r.official_url for r in recs}),
    }


def check_urls(urls: list[str]) -> list[str]:
    """URLs que NO responden (HTTP 2xx). Usa el cliente de los conectores: robots.txt y rate limit."""
    from connectors.http import PoliteClient

    failed = []
    with PoliteClient() as client:
        for url in urls:
            try:
                client.get_html(url)
            except Exception as exc:  # 4xx/5xx, red, robots
                failed.append(f"{url} ({type(exc).__name__})")
    return failed


def render(benchmark: dict, systems: dict[str, dict], trace: dict, failed_urls: list[str] | None) -> str:
    def pct(a: int, b: int) -> str:
        return f"{a} de {b} ({100 * a / b:.0f} %)" if b else "n/a"

    t = [
        f"# Evaluación final: recomendaciones y trazabilidad — {date.today().isoformat()} (SCRUM-78)",
        "",
        f"Generado con `uv run python -m evaluation.final`. Benchmark `evaluation/benchmark.json` "
        f"v{benchmark['version']} ({len(benchmark['queries'])} consultas, dataset {benchmark['dataset']}); "
        "interpretaciones del LLM fijadas en `evaluation/interpretations.json` para que el resultado sea reproducible.",
        "",
        "## 1. Calidad del ranking",
        "",
        "| Sistema | P@5 (≥1) | P@10 (≥1) | MRR (≥1) | P@5 (=2) | P@10 (=2) | MRR (=2) |",
        "|---|---|---|---|---|---|---|",
    ]
    for key, result in systems.items():
        a, b = result["thresholds"][1]["mean"], result["thresholds"][2]["mean"]
        name = f"**{SYSTEMS[key]}**" if key == "recommender" else SYSTEMS[key]
        t.append(
            f"| {name} | {a['p@5']:.3f} | {a['p@10']:.3f} | {a['mrr']:.3f} | {b['p@5']:.3f} | {b['p@10']:.3f} "
            f"| {b['mrr']:.3f} |"
        )
    t += [
        "",
        "«≥1»: grupos relevantes o muy relevantes; «=2»: solo muy relevantes (7 consultas con juicios de grado 2).",
        "El sistema que usa el asistente es el de la última fila.",
        "",
        "### Top-5 del sistema completo por consulta",
        "",
        "| Consulta | P@5 (máx.) | 1.er relevante | Top-5 |",
        "|---|---|---|---|",
    ]
    rec_rows = {r["id"]: r for r in systems["recommender"]["thresholds"][1]["per_query"]}
    for q in trace["per_query"]:
        r = rec_rows[q["id"]]
        first = r["first_relevant_rank"] or "> 50"
        t.append(
            f"| {q['id']} · {q['topic']} | {r['p@5']:.2f} ({r['max_p@5']:.2f}) | {first} | "
            + "; ".join(q["top"])
            + " |"
        )
    n = trace["n"]
    t += [
        "",
        "## 2. Trazabilidad de las recomendaciones",
        "",
        f"Sobre las {n} recomendaciones del top-5 de las {len(trace['per_query'])} consultas:",
        "",
        "| Comprobación | Resultado |",
        "|---|---|",
        f"| Con fuente oficial (URL `https` de la ficha del grupo) | {pct(trace['with_source'], n)} |",
        f"| Con evidencia estructurada (líneas que la justifican) | {pct(trace['with_evidence'], n)} |",
        f"| Con score desglosado coherente (las aportaciones suman el score) | {pct(trace['with_breakdown'], n)} |",
    ]
    if failed_urls is not None:
        u = len(trace["urls"])
        t.append(f"| URLs oficiales distintas que responden (HTTP 2xx) | {pct(u - len(failed_urls), u)} |")
    t += [
        "",
        "## 3. Duplicados",
        "",
        f"Grupos repetidos dentro de un mismo top-5: **{sum(q['duplicates'] for q in trace['per_query'])}** "
        "(mismo id, mismo nombre normalizado o marcados como duplicados por `pipeline.dedupe`).",
        "",
    ]
    if failed_urls:
        t += ["URLs que no respondieron:", ""] + [f"- {x}" for x in failed_urls] + [""]
    return "\n".join(t)


def main(argv: list[str] | None = None) -> None:
    import psycopg
    from psycopg.rows import dict_row

    from backend.app.config import get_settings
    from backend.app.embeddings import Embedder

    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--database-url", default=os.environ.get("DATABASE_URL") or get_settings().database_url)
    ap.add_argument("--check-urls", action="store_true", help="comprueba que las URLs oficiales responden")
    ap.add_argument("--out", type=Path, help="escribe el informe Markdown en esta ruta")
    args = ap.parse_args(argv)
    if not args.database_url:
        ap.error("falta DATABASE_URL")
    benchmark = load_benchmark()
    settings = get_settings()
    llm = None
    if settings.gemini_api_key:
        from backend.app.llm import GeminiClient

        llm = GeminiClient(settings)
    interpreter = Interpreter(llm, INTERPRETATIONS)
    embedder = Embedder()
    with psycopg.connect(args.database_url) as plain:
        lexical = evaluate(benchmark, lexical_searcher(plain))
    with psycopg.connect(args.database_url, row_factory=dict_row) as conn:
        conn.execute("SET search_path = public, extensions")
        systems = {
            "lexical": lexical,
            "semantic": evaluate(benchmark, semantic_searcher(conn, embedder)),
            "hybrid": evaluate(benchmark, recommender_searcher(conn, embedder)),
            "concepts": evaluate(benchmark, concepts_searcher(conn, interpreter)),
            "recommender": evaluate(benchmark, recommender_searcher(conn, embedder, interpreter)),
        }
        trace = traceability(conn, embedder, interpreter, benchmark)
    failed = check_urls(trace["urls"]) if args.check_urls else None
    report = render(benchmark, systems, trace, failed)
    print(report)
    if args.out:
        args.out.parent.mkdir(parents=True, exist_ok=True)
        args.out.write_text(report, encoding="utf-8")


if __name__ == "__main__":
    main()
