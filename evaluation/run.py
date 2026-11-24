"""Ejecuta el benchmark de consultas (SCRUM-75) contra la búsqueda y calcula Precision@5, Precision@10
y MRR (SCRUM-76). Un solo comando:

    uv run python -m evaluation.run [--system lexical|semantic|hybrid|concepts|recommender]
                                    [--database-url URL] [--out docs/evaluacion/resultados.md]

Por defecto usa DATABASE_URL (variable de entorno o `.env`). La relevancia es binaria con dos umbrales:
`≥1` (relevante o muy relevante) y `=2` (solo muy relevante). Criterios en docs/evaluacion/benchmark.md.
"""

from __future__ import annotations

import argparse
import json
import os
import time
from collections.abc import Callable
from contextlib import nullcontext
from datetime import date
from pathlib import Path

from .metrics import max_precision_at_k, ndcg_at_k, precision_at_k, reciprocal_rank, summarize

ROOT = Path(__file__).resolve().parents[1]
BENCHMARK = Path(__file__).with_name("benchmark.json")
DEPTH = 50  # profundidad del ranking que se pide al buscador (para MRR)
METRICS = ("p@5", "p@10", "mrr", "ndcg@5", "ndcg@10")

INTERPRETATIONS = Path(__file__).with_name("interpretations.json")
SYSTEMS = {
    "lexical": "búsqueda léxica (search_lexical)",
    "semantic": "búsqueda semántica (embeddings + search_semantic_groups)",
    "hybrid": "búsqueda híbrida (recomendador sin LLM: semántica + léxica)",
    "concepts": "asistente del Sprint 1: conceptos (Gemini) + search_concepts",
    "recommender": "recomendador del asistente: conceptos (Gemini) + semántica + léxica",
}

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


class _ConnPool:
    """Adaptador: las funciones del backend esperan un pool; aquí basta una conexión (con dict_row)."""

    def __init__(self, conn):
        self._conn = conn

    def connection(self):
        return nullcontext(self._conn)


KEYS_SQL = """
SELECT g.id, u.code, g.external_id
FROM research_group g JOIN university u ON u.id = g.university_id
WHERE g.id = ANY(%s)
"""


def _keys(dict_conn, ids: list[int]) -> list[GroupKey]:
    keys = {r["id"]: (r["code"], r["external_id"]) for r in dict_conn.execute(KEYS_SQL, (ids,)).fetchall()}
    return [keys[i] for i in ids if i in keys]


class Interpreter:
    """Interpretación de cada consulta con el LLM (conceptos y perfil), con caché en disco.

    La salida del LLM varía un poco entre ejecuciones; guardarla (`--interpretations fichero.json`) hace que el
    benchmark del asistente sea reproducible y no gaste cuota al repetirlo."""

    def __init__(self, llm, cache_path: Path | None = None):
        self.llm, self.path = llm, cache_path
        self.cache: dict[str, dict] = {}
        if cache_path and cache_path.exists():
            self.cache = json.loads(cache_path.read_text(encoding="utf-8"))

    def __call__(self, q: str):
        from backend.app.chat import Interpretation, interpret
        from backend.app.llm import LLMError

        if q in self.cache:
            return Interpretation.model_validate(self.cache[q])
        if self.llm is None:
            raise SystemExit(f"Sin GEMINI_API_KEY y sin interpretación guardada para: {q}")
        for attempt in range(3):  # la API puede estar saturada un momento
            try:
                interp = interpret(self.llm, [{"role": "user", "content": q}])
                break
            except LLMError:
                if attempt == 2:
                    raise
                time.sleep(5 * (attempt + 1))
        self.cache[q] = interp.model_dump()
        if self.path:
            self.path.write_text(json.dumps(self.cache, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
        return interp


CONCEPTS_ONLY_SQL = """
SELECT group_id FROM search_concepts(%s::jsonb, %s, NULL, %s, NULL)
"""


def concepts_searcher(dict_conn, interpreter: Interpreter) -> Searcher:
    """Recuperación del asistente del Sprint 1: conceptos del LLM + `search_concepts` (solo léxica)."""

    def search(q: str) -> list[GroupKey]:
        interp = interpreter(q)
        params = (json.dumps(interp.concepts, ensure_ascii=False), interp.universities, DEPTH)
        return _keys(dict_conn, [r["group_id"] for r in dict_conn.execute(CONCEPTS_ONLY_SQL, params).fetchall()])

    return search


def semantic_searcher(dict_conn, embedder) -> Searcher:
    """Búsqueda semántica (SCRUM-45): `search_semantic_groups` con el embedding de la consulta."""
    from backend.app.search import semantic_search

    pool = _ConnPool(dict_conn)

    def search(q: str) -> list[GroupKey]:
        rows = semantic_search(pool, embedder, q, limit=DEPTH, min_score=0)
        return _keys(dict_conn, [r["group_id"] for r in rows])

    return search


def recommender_searcher(dict_conn, embedder, interpreter: Interpreter | None = None) -> Searcher:
    """Recomendador (SCRUM-47): semántica + léxica ponderadas. Sin `interpreter` es la búsqueda híbrida de
    /search (texto literal); con él, la recuperación de /chat (conceptos del LLM)."""
    from backend.app.ranking import rank

    pool = _ConnPool(dict_conn)

    def search(q: str) -> list[GroupKey]:
        interp = interpreter(q) if interpreter else None
        result = rank(
            pool,
            embedder,
            query=q,
            concepts=interp.concepts if interp else None,
            universities=interp.universities if interp else None,
            limit=DEPTH,
        )
        return _keys(dict_conn, [r.group_id for r in result.results])

    return search


def evaluate(benchmark: dict, search: Searcher) -> dict:
    """Devuelve, para cada umbral de relevancia, las métricas por consulta y la media."""
    rankings = {q["id"]: search(q["query"]) for q in benchmark["queries"]}
    out: dict = {"rankings": rankings, "thresholds": {}}
    for threshold in (1, 2):
        rows = []
        for q in benchmark["queries"]:
            rel = {(r["university_code"], r["external_id"]) for r in q["relevant"] if r["grade"] >= threshold}
            grades = {(r["university_code"], r["external_id"]): r["grade"] for r in q["relevant"]}
            grades = {k: g for k, g in grades.items() if k in rel}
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
                    "ndcg@5": ndcg_at_k(ranked, grades, 5),
                    "ndcg@10": ndcg_at_k(ranked, grades, 10),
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
            f"MRR = {m['mrr']:.3f} · NDCG@5 = {m['ndcg@5']:.3f} · NDCG@10 = {m['ndcg@10']:.3f}",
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
    ap.add_argument(
        "--system",
        choices=list(SYSTEMS),
        default="lexical",
        help="; ".join(f"{k}: {v}" for k, v in SYSTEMS.items()),
    )
    ap.add_argument(
        "--interpretations",
        type=Path,
        default=INTERPRETATIONS,
        help="caché JSON de las interpretaciones del LLM (concepts y recommender); se crea si no existe",
    )
    ap.add_argument("--out", type=Path, help="escribe el informe Markdown en esta ruta")
    ap.add_argument("--json", type=Path, help="escribe también los resultados en JSON")
    args = ap.parse_args(argv)
    if not args.database_url:
        ap.error("falta DATABASE_URL")

    benchmark = load_benchmark()
    label = SYSTEMS[args.system]
    with psycopg.connect(args.database_url) as conn:
        if args.system == "lexical":
            search = lexical_searcher(conn)
        else:
            from psycopg.rows import dict_row

            conn.row_factory = dict_row
            conn.execute("SET search_path = public, extensions")
            embedder = interpreter = None
            if args.system in ("semantic", "hybrid", "recommender"):
                from backend.app.embeddings import Embedder

                embedder = Embedder()
            if args.system in ("concepts", "recommender"):
                from backend.app.llm import GeminiClient

                settings = get_settings()
                llm = GeminiClient(settings) if settings.gemini_api_key else None
                interpreter = Interpreter(llm, args.interpretations)
            search = {
                "semantic": lambda: semantic_searcher(conn, embedder),
                "hybrid": lambda: recommender_searcher(conn, embedder),
                "concepts": lambda: concepts_searcher(conn, interpreter),
                "recommender": lambda: recommender_searcher(conn, embedder, interpreter),
            }[args.system]()
        result = evaluate(benchmark, search)
    report = render(benchmark, result, label)
    print(report)
    if args.out:
        args.out.parent.mkdir(parents=True, exist_ok=True)
        args.out.write_text(report, encoding="utf-8")
    if args.json:
        payload = {**result, "rankings": {k: [list(x) for x in v] for k, v in result["rankings"].items()}}
        args.json.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")


if __name__ == "__main__":
    main()
