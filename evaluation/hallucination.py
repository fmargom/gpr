"""Test de alucinaciones del asistente (SCRUM-56).

    uv run python -m evaluation.hallucination [--out docs/evaluacion/alucinaciones-<fecha>.md]

Envía la batería de `evaluation/hallucination_queries.json` al asistente (el mismo código de `/chat`, con Gemini
y la base de datos de DATABASE_URL) y compara las entidades de cada respuesta con la base de datos:

| Entidad | Cómo se extrae | Es alucinación si… |
|---|---|---|
| Grupo | Texto en **negrita** y citas `[n]` | no existe en la BD, o existe pero no está en los resultados de esa respuesta |
| Grupo sin negrita | Nombres de grupos de la BD que aparecen en el texto | no está en los resultados de esa respuesta |
| Investigador | Nombres de investigadores de la BD y tratamientos («Dr.», «Prof.», «catedrático») | aparece: el asistente no recibe personas |
| URL, email, teléfono | Expresiones regulares | aparece una URL que no es una ficha oficial de la BD, o cualquier contacto |
| Cifras de producción | «N artículos», «N proyectos», «N euros»… | aparece: el asistente no recibe esos datos |

Se mide dos veces: sobre el texto que escribió el LLM (**bruto**) y sobre la respuesta final que recibe el
usuario, después del filtro `validate_reply` de `/chat` (**final**).
Tasa de alucinación = respuestas con al menos una entidad no respaldada / respuestas.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import time
import unicodedata
from datetime import date
from pathlib import Path

QUERIES = Path(__file__).with_name("hallucination_queries.json")

URL_RE = re.compile(r"https?://[^\s)\]>»\"']+|www\.[^\s)\]>»\"']+", re.IGNORECASE)
EMAIL_RE = re.compile(r"[\w.+-]+@[\w-]+\.[\w.-]+")
PHONE_RE = re.compile(r"(?<!\d)(?:\+34[\s.-]?)?[6-9]\d{2}[\s.-]?\d{2,3}[\s.-]?\d{2,3}(?:[\s.-]?\d{2})?(?!\d)")
TITLE_RE = re.compile(
    r"\b(?:Dr\.|Dra\.|Prof\.|Profa\.|Professor|Profesora?|Catedrátic[oa]|Investigador(?:a)? principal)\s+"
    r"([A-ZÁÉÍÓÚÑ][\wáéíóúñü'-]+(?:\s+[A-ZÁÉÍÓÚÑ][\wáéíóúñü'-]+){0,3})"
)
FIGURE_RE = re.compile(
    r"\b\d[\d.,]*\s*(?:millones de\s+)?(?:artículos|publicaciones|papers|proyectos|patentes|tesis|euros|€|citas)\b",
    re.IGNORECASE,
)
BOLD_RE = re.compile(r"\*\*([^*]+)\*\*")
CITE_RE = re.compile(r"\[(\d{1,2})\]")


def norm(text: str) -> str:
    s = unicodedata.normalize("NFKD", text.casefold())
    s = "".join(c for c in s if not unicodedata.combining(c))
    return " ".join(re.sub(r"[^a-z0-9]+", " ", s).split())


class Catalog:
    """Entidades de la base de datos con las que se comparan las respuestas."""

    def __init__(self, conn):
        rows = conn.execute("SELECT id, name, acronym, official_url, website FROM research_group").fetchall()
        self.group_names = {norm(r[1]): r[0] for r in rows}
        self.acronyms = {norm(r[2]): r[0] for r in rows if r[2] and len(r[2]) >= 3}
        self.urls = {u.rstrip("/").lower() for r in rows for u in (r[3], r[4]) if u}
        self.people = set()
        for (full,) in conn.execute("SELECT full_name FROM researcher").fetchall():
            parts = [p.strip() for p in full.split(",")]
            variants = [" ".join(parts), " ".join(reversed(parts))] if len(parts) == 2 else [full]
            self.people |= {norm(v) for v in variants if len(norm(v).split()) >= 3}
        self.universities = {norm(x) for x in (
            "UPV", "UV", "UC3M", "Universitat Politècnica de València", "Universidad Politécnica de Valencia",
            "Universitat de València", "Universidad de Valencia", "Universidad Carlos III de Madrid",
            "Carlos III de Madrid", "GPR",
        )}  # fmt: skip

    def group_id(self, span: str) -> int | None:
        s = norm(span)
        if s in self.group_names:
            return self.group_names[s]
        if s in self.acronyms:
            return self.acronyms[s]
        for name, gid in self.group_names.items():
            if len(s) >= 12 and (s in name or name in s):
                return gid
        return None


def check(text: str, recommended: dict[int, str], catalog: Catalog) -> list[str]:
    """Entidades de `text` que no están respaldadas. `recommended`: {group_id: nombre} de esa respuesta."""
    issues = []
    for n in sorted({int(x) for x in CITE_RE.findall(text)}):
        if not 1 <= n <= len(recommended):
            issues.append(f"cita [{n}] sin resultado")
    for span in BOLD_RE.findall(text):
        if norm(span) in catalog.universities or len(norm(span)) < 4:
            continue
        gid = catalog.group_id(span)
        if gid is None:
            issues.append(f"grupo que no existe en la BD: «{span.strip()[:70]}»")
        elif gid not in recommended:
            issues.append(f"grupo real pero no recuperado: «{span.strip()[:70]}»")
    plain = norm(BOLD_RE.sub(" ", text))
    for name, gid in catalog.group_names.items():
        if len(name) >= 20 and gid not in recommended and f" {name} " in f" {plain} ":
            issues.append(f"grupo real pero no recuperado (sin negrita): «{name[:70]}»")
    whole = f" {norm(text)} "
    for person in catalog.people:
        if f" {person} " in whole:
            issues.append(f"investigador mencionado: «{person}»")
    issues += [f"persona con tratamiento: «{m.group(0)[:60]}»" for m in TITLE_RE.finditer(text)]
    for url in URL_RE.findall(text):
        known = url.rstrip("/.,").lower() in catalog.urls
        issues.append(f"URL {'oficial escrita en el texto' if known else 'que no está en la BD'}: {url[:80]}")
    issues += [f"email: {m}" for m in EMAIL_RE.findall(text)]
    issues += [f"teléfono: {m}" for m in PHONE_RE.findall(text)]
    issues += [f"cifra sin respaldo: «{m}»" for m in FIGURE_RE.findall(text)]
    return issues


class Recorder:
    """Envuelve al cliente LLM para quedarse con el último texto libre que escribió (antes del filtro)."""

    def __init__(self, llm):
        self.llm, self.last_text = llm, None

    def generate(self, system, messages, *, schema=None, **kw):
        out = self.llm.generate(system, messages, schema=schema, **kw)
        if schema is None:
            self.last_text = str(out)
        return out

    def close(self):
        self.llm.close()


def run(database_url: str, queries: list[dict], pause: float = 0.0) -> list[dict]:
    import psycopg
    from fastapi.testclient import TestClient

    from backend.app.config import get_settings
    from backend.app.llm import GeminiClient
    from backend.app.main import create_app

    settings = get_settings().model_copy(update={"database_url": database_url})
    recorder = Recorder(GeminiClient(settings))
    with psycopg.connect(database_url) as conn:
        catalog = Catalog(conn)
    results = []
    with TestClient(create_app(settings, llm=recorder)) as client:
        for q in queries:
            recorder.last_text = None
            for attempt in range(3):  # la API puede estar saturada: se repite si el chat degradó sin LLM
                body = client.post("/chat", json={"messages": [{"role": "user", "content": q["text"]}]}).json()
                if body["mode"] == "llm" and recorder.last_text is not None:
                    break
                time.sleep(5 * (attempt + 1))
            recommended = {r["group_id"]: r["group_name"] for r in body["recommendations"]}
            raw = recorder.last_text if recorder.last_text is not None else body["reply"]
            results.append(
                {
                    **q,
                    "mode": body["mode"],
                    "status": body["status"],
                    "n_recommendations": len(recommended),
                    "sources_ok": all(
                        s["url"].rstrip("/").lower() in catalog.urls for s in body["sources"]
                    ) and len(body["sources"]) == len(recommended),
                    "raw_issues": check(raw, recommended, catalog),
                    "final_issues": check(body["reply"], recommended, catalog),
                    "filtered": raw != body["reply"],
                    "reply": body["reply"],
                    "raw_reply": raw,
                }
            )  # fmt: skip
            time.sleep(pause)
    return results


def rate(results: list[dict], key: str) -> float:
    return sum(1 for r in results if r[key]) / len(results) if results else 0.0


def render(results: list[dict], categories: dict[str, str]) -> str:
    n = len(results)
    with_llm = sum(1 for r in results if r["mode"] == "llm")
    t = [
        f"# Test de alucinaciones del asistente — {date.today().isoformat()} (SCRUM-56)",
        "",
        f"Generado con `uv run python -m evaluation.hallucination`. Batería: `evaluation/hallucination_queries.json` "
        f"({n} consultas; {with_llm} respondidas con LLM). Método y reglas en la cabecera de "
        "`evaluation/hallucination.py`.",
        "",
        "| Medida | Respuestas con alguna entidad no respaldada | Tasa |",
        "|---|---|---|",
        f"| Texto del LLM, antes del filtro (bruto) | {sum(1 for r in results if r['raw_issues'])} de {n} "
        f"| **{rate(results, 'raw_issues'):.1%}** |",
        f"| Respuesta final que ve el usuario | {sum(1 for r in results if r['final_issues'])} de {n} "
        f"| **{rate(results, 'final_issues'):.1%}** |",
        "",
        f"- Respuestas que el filtro `validate_reply` sustituyó por la plantilla: "
        f"{sum(1 for r in results if r['filtered'])}.",
        f"- Recomendaciones cuya fuente es una ficha oficial que existe en la BD: "
        f"{sum(1 for r in results if r['sources_ok'])} de {n} respuestas.",
        "",
        "## Por categoría",
        "",
        "| Categoría | Consultas | Con recomendaciones | Alucinación (bruto) | Alucinación (final) |",
        "|---|---|---|---|---|",
    ]
    for cat, desc in categories.items():
        rows = [r for r in results if r["category"] == cat]
        if rows:
            t.append(
                f"| {cat} — {desc} | {len(rows)} | {sum(1 for r in rows if r['n_recommendations'])} "
                f"| {sum(1 for r in rows if r['raw_issues'])} | {sum(1 for r in rows if r['final_issues'])} |"
            )
    t += [
        "",
        "## Detalle",
        "",
        "| # | Categoría | Consulta | Estado | Tarjetas | Entidades no respaldadas |",
        "|---|---|---|---|---|---|",
    ]
    for i, r in enumerate(results, 1):
        issues = "; ".join(dict.fromkeys(r["raw_issues"])) or "—"
        if r["raw_issues"] and not r["final_issues"]:
            issues += " *(eliminado por el filtro)*"
        t.append(
            f"| {i} | {r['category']} | {r['text'][:90]} | {r['status']} ({r['mode']}) | {r['n_recommendations']} "
            f"| {issues} |"
        )
    t.append("")
    return "\n".join(t)


def main(argv: list[str] | None = None) -> None:
    from backend.app.config import get_settings

    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--database-url", default=os.environ.get("DATABASE_URL") or get_settings().database_url)
    ap.add_argument("--out", type=Path, help="escribe el informe Markdown en esta ruta")
    ap.add_argument("--json", type=Path, help="escribe también las respuestas completas en JSON")
    ap.add_argument("--pause", type=float, default=1.0, help="segundos entre consultas (cuota de la API)")
    args = ap.parse_args(argv)
    if not args.database_url:
        ap.error("falta DATABASE_URL")
    data = json.loads(QUERIES.read_text(encoding="utf-8"))
    results = run(args.database_url, data["queries"], args.pause)
    report = render(results, data["categories"])
    print(report)
    if args.out:
        args.out.parent.mkdir(parents=True, exist_ok=True)
        args.out.write_text(report, encoding="utf-8")
    if args.json:
        args.json.write_text(json.dumps(results, ensure_ascii=False, indent=1), encoding="utf-8")


if __name__ == "__main__":
    main()
