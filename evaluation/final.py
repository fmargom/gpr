"""Evaluación final del sistema completo (SCRUM-78, ampliada en SCRUM-123).

    uv run python -m evaluation.final [--check-urls [--url-sample 200]] [--out docs/evaluacion/evaluacion-v1.md]

Para las consultas del benchmark ejecuta el recomendador tal como lo usa el asistente (conceptos del LLM guardados
en `evaluation/interpretations.json` + semántica + léxica) y mide:

1. **Calidad del ranking**: Precision@5/@10, MRR y NDCG@5/@10 (relevancia graduada), para todos los sistemas.
2. **Trazabilidad**: porcentaje de recomendaciones del top-5 con fuente oficial y con evidencia (líneas que
   la justifican); con `--check-urls`, % de URLs oficiales válidas (HTTP HEAD con timeout, 1 petición/s por host
   y caché en `data/cache/url_check.json`) sobre las del top-5 más una muestra aleatoria del catálogo.
3. **Cobertura**: % de grupos con líneas y con investigadores, por universidad, y % de investigadores con grupo.
4. **Duplicados**: grupos repetidos dentro de un mismo top-5 y % de grupos/investigadores marcados `duplicate_of`.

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

COVERAGE_SQL = """
SELECT u.code AS university,
       count(*) AS groups,
       count(*) FILTER (WHERE g.duplicate_of IS NOT NULL) AS groups_duplicate,
       count(*) FILTER (WHERE EXISTS (
           SELECT 1 FROM research_line l WHERE l.group_id = g.id AND NOT ('empty' = ANY(l.quality_flags))
       )) AS groups_with_lines,
       count(*) FILTER (WHERE EXISTS (SELECT 1 FROM group_researcher gr WHERE gr.group_id = g.id))
           AS groups_with_researchers
FROM research_group g JOIN university u ON u.id = g.university_id
WHERE g.external_id NOT LIKE 'SEED-%'
GROUP BY u.code ORDER BY u.code
"""

RESEARCHER_SQL = """
SELECT count(*) AS researchers,
       count(*) FILTER (WHERE r.duplicate_of IS NOT NULL) AS researchers_duplicate,
       count(*) FILTER (WHERE EXISTS (SELECT 1 FROM group_researcher gr WHERE gr.researcher_id = r.id))
           AS researchers_in_groups
FROM researcher r
"""


def _ratio(a: int, b: int) -> float:
    return a / b if b else 0.0


def coverage_summary(rows: list[dict], researchers: dict) -> dict:
    """Agrega las filas por universidad de COVERAGE_SQL y calcula porcentajes (0–1). Función pura."""
    keys = ("groups", "groups_duplicate", "groups_with_lines", "groups_with_researchers")
    total = {k: sum(r[k] for r in rows) for k in keys}

    def pcts(r: dict) -> dict:
        return {
            **r,
            "pct_lines": _ratio(r["groups_with_lines"], r["groups"]),
            "pct_researchers": _ratio(r["groups_with_researchers"], r["groups"]),
            "pct_duplicate": _ratio(r["groups_duplicate"], r["groups"]),
        }

    n = researchers.get("researchers", 0)
    return {
        "by_university": [pcts(r) for r in rows],
        "total": pcts({"university": "Total", **total}),
        "researchers": {
            "researchers": n,
            "researchers_duplicate": researchers.get("researchers_duplicate", 0),
            "researchers_in_groups": researchers.get("researchers_in_groups", 0),
            "pct_duplicate": _ratio(researchers.get("researchers_duplicate", 0), n),
            "pct_in_groups": _ratio(researchers.get("researchers_in_groups", 0), n),
        },
    }


def coverage(dict_conn) -> dict:
    rows = dict_conn.execute(COVERAGE_SQL).fetchall()
    return coverage_summary(rows, dict_conn.execute(RESEARCHER_SQL).fetchone())


def url_sample(dict_conn, n: int) -> list[str]:
    """Muestra aleatoria (reproducible) de URLs oficiales del catálogo, además de las del top-5."""
    if n <= 0:
        return []
    dict_conn.execute("SELECT setseed(0.42)")
    rows = dict_conn.execute(
        "SELECT official_url FROM research_group WHERE external_id NOT LIKE 'SEED-%%' ORDER BY random() LIMIT %s",
        (n,),
    ).fetchall()
    return [r["official_url"] for r in rows]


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


def check_urls(urls: list[str], timeout: float = 10.0, min_interval: float = 1.0) -> list:
    """Comprueba las URLs con HEAD (evaluation/urls.py) y devuelve la lista de UrlStatus."""
    from .urls import check_urls as _check
    from .urls import httpx_fetcher, load_cache, save_cache

    cache = load_cache()
    fetch, close = httpx_fetcher(timeout)
    try:
        return _check(urls, fetch, min_interval=min_interval, cache=cache)
    finally:
        close()
        save_cache(cache)


def _pct(a: int, b: int) -> str:
    return f"{a} de {b} ({100 * a / b:.0f} %)" if b else "n/a"


def render_coverage(cov: dict) -> list[str]:
    t = [
        "## 3. Cobertura del catálogo",
        "",
        "| Universidad | Grupos | Con líneas | Con investigadores | Marcados duplicados |",
        "|---|---|---|---|---|",
    ]
    for r in [*cov["by_university"], cov["total"]]:
        t.append(
            f"| {r['university']} | {r['groups']} | {_pct(r['groups_with_lines'], r['groups'])} "
            f"| {_pct(r['groups_with_researchers'], r['groups'])} | {_pct(r['groups_duplicate'], r['groups'])} |"
        )
    rs = cov["researchers"]
    t += [
        "",
        f"Investigadores: {rs['researchers']}; con al menos un grupo: "
        f"{_pct(rs['researchers_in_groups'], rs['researchers'])}; marcados duplicados: "
        f"{_pct(rs['researchers_duplicate'], rs['researchers'])}.",
        "",
    ]
    return t


def render(
    benchmark: dict,
    systems: dict[str, dict],
    trace: dict,
    url_results: list | None,
    cov: dict | None = None,
) -> str:
    t = [
        f"# Evaluación final — {date.today().isoformat()} (SCRUM-78, SCRUM-123)",
        "",
        f"Generado con `uv run python -m evaluation.final`. Benchmark `evaluation/benchmark.json` "
        f"v{benchmark['version']} ({len(benchmark['queries'])} consultas, dataset {benchmark['dataset']}); "
        "interpretaciones del LLM fijadas en `evaluation/interpretations.json` para que el resultado sea reproducible.",
        "",
        "## 1. Calidad del ranking",
        "",
        "| Sistema | P@5 (≥1) | P@10 (≥1) | MRR (≥1) | NDCG@5 | NDCG@10 | P@5 (=2) | P@10 (=2) | MRR (=2) |",
        "|---|---|---|---|---|---|---|---|---|",
    ]
    for key, result in systems.items():
        a, b = result["thresholds"][1]["mean"], result["thresholds"][2]["mean"]
        name = f"**{SYSTEMS[key]}**" if key == "recommender" else SYSTEMS[key]
        t.append(
            f"| {name} | {a['p@5']:.3f} | {a['p@10']:.3f} | {a['mrr']:.3f} | {a['ndcg@5']:.3f} | {a['ndcg@10']:.3f} "
            f"| {b['p@5']:.3f} | {b['p@10']:.3f} | {b['mrr']:.3f} |"
        )
    t += [
        "",
        "«≥1»: grupos relevantes o muy relevantes; «=2»: solo muy relevantes (consultas con juicios de grado 2).",
        "NDCG usa la relevancia graduada (ganancia 2^grado − 1): premia colocar arriba los «muy relevantes».",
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
        f"| Con fuente oficial (URL `https` de la ficha del grupo) | {_pct(trace['with_source'], n)} |",
        f"| Con evidencia estructurada (líneas que la justifican) | {_pct(trace['with_evidence'], n)} |",
        f"| Con score desglosado coherente (las aportaciones suman el score) | {_pct(trace['with_breakdown'], n)} |",
    ]
    failed = []
    if url_results is not None:
        ok = sum(1 for r in url_results if r.ok)
        failed = [r for r in url_results if not r.ok]
        t.append(
            f"| URLs oficiales válidas (HTTP 2xx/3xx; top-5 + muestra del catálogo) | {_pct(ok, len(url_results))} |"
        )
    t.append("")
    if cov is not None:
        t += render_coverage(cov)
    t += [
        "## 4. Duplicados",
        "",
        f"Grupos repetidos dentro de un mismo top-5: **{sum(q['duplicates'] for q in trace['per_query'])}** "
        "(mismo id, mismo nombre normalizado o marcados como duplicados por `pipeline.dedupe`).",
    ]
    if cov is not None:
        tot, rs = cov["total"], cov["researchers"]
        t.append(
            f"Marcados `duplicate_of` en el catálogo: grupos {_pct(tot['groups_duplicate'], tot['groups'])}; "
            f"investigadores {_pct(rs['researchers_duplicate'], rs['researchers'])}."
        )
    t.append("")
    if failed:
        t += ["URLs que no respondieron:", ""]
        t += [f"- {r.url} ({r.status or r.error})" for r in failed] + [""]
    return "\n".join(t)


def main(argv: list[str] | None = None) -> None:
    import psycopg
    from psycopg.rows import dict_row

    from backend.app.config import get_settings
    from backend.app.embeddings import Embedder

    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--database-url", default=os.environ.get("DATABASE_URL") or get_settings().database_url)
    ap.add_argument("--check-urls", action="store_true", help="comprueba con HEAD que las URLs oficiales responden")
    ap.add_argument("--url-sample", type=int, default=200, help="URLs aleatorias del catálogo a comprobar además")
    ap.add_argument("--url-timeout", type=float, default=10.0, help="timeout por petición, en segundos")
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
        cov = coverage(conn)
        sample = url_sample(conn, args.url_sample) if args.check_urls else []
    url_results = check_urls(trace["urls"] + sample, args.url_timeout) if args.check_urls else None
    report = render(benchmark, systems, trace, url_results, cov)
    print(report)
    if args.out:
        args.out.parent.mkdir(parents=True, exist_ok=True)
        args.out.write_text(report, encoding="utf-8")


if __name__ == "__main__":
    main()
