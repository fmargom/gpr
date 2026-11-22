"""Genera y guarda los embeddings del corpus (SCRUM-44). Se ejecuta UNA vez tras cargar el dataset:

    uv run python -m backend.app.embeddings --download fp32      # una vez (~450 MB, no se versiona)
    DATABASE_URL=postgresql://... uv run python -m pipeline.embed [--force]

- Un vector por línea (nombre + descripción) y uno por grupo (nombre, sigla, área, descripción y nombres de sus
  líneas), en las columnas `embedding vector(384)` de pgvector.
- Modelo: el de `backend/app/embeddings.py` (D-22), variante `fp32`. Las consultas usan la variante cuantizada
  del mismo modelo (coseno medio entre ambas: 0,999).
- **No se recalcula** lo que ya está: cada fila guarda el modelo (`embedding_model`) y el hash del texto
  (`embedding_text_md5`); solo se procesan las filas nuevas, las que han cambiado de texto o las de otro modelo.
- Las líneas marcadas `empty` (SCRUM-39) no tienen texto útil y se quedan sin embedding.
- Capacidades (SCRUM-128): un vector por capacidad (nombre + descripción), con el mismo modelo y la misma
  regla de "solo las nuevas o modificadas".
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import time

import psycopg

from backend.app.embeddings import DEFAULT_MODEL, MODELS, Embedder, to_pgvector

NAME_ONLY_FLAGS = {"placeholder_description", "repeated_description"}


def model_tag(name: str = DEFAULT_MODEL, variant: str = "fp32") -> str:
    return f"{name}@{MODELS[name].revision[:8]}/{variant}"


def line_text(name: str, description: str | None, flags: list[str] | None) -> str | None:
    """Texto que se vectoriza de una línea; None si no tiene texto útil."""
    flags = set(flags or [])
    if "empty" in flags:
        return None
    if description and not (flags & NAME_ONLY_FLAGS):
        return f"{name}. {description}"
    return name


def capability_text(name: str, description: str | None) -> str:
    """Texto que se vectoriza de una capacidad: nombre y, si la hay, descripción (recortada)."""
    return f"{name}. {description[:1500]}" if description else name


def group_text(name: str, acronym: str | None, area: str | None, description: str | None, lines: list[str]) -> str:
    return " ".join(p for p in [name, acronym, area, description, "; ".join(lines)] if p)


def _md5(text: str) -> str:
    return hashlib.md5(text.encode("utf-8")).hexdigest()  # noqa: S324 (huella de cambio, no seguridad)


def pending(conn: psycopg.Connection, tag: str, force: bool = False) -> dict[str, list[tuple[int, str | None]]]:
    """Filas cuyo embedding falta o está desfasado: {tabla: [(id, texto | None)]}."""
    lines = conn.execute(
        "SELECT id, group_id, name, description, quality_flags, embedding_model, embedding_text_md5, "
        "embedding IS NOT NULL FROM research_line ORDER BY id"
    ).fetchall()
    groups = conn.execute(
        "SELECT id, name, acronym, area, description, embedding_model, embedding_text_md5, embedding IS NOT NULL "
        "FROM research_group ORDER BY id"
    ).fetchall()
    out: dict[str, list[tuple[int, str | None]]] = {"research_line": [], "research_group": [], "capability": []}
    names_by_group: dict[int, list[str]] = {}
    for id_, group_id, name, desc, flags, model, md5, has in lines:
        text = line_text(name, desc, flags)
        if text is None:
            if has:
                out["research_line"].append((id_, None))
            continue
        names_by_group.setdefault(group_id, []).append(name)
        if force or not has or model != tag or md5 != _md5(text):
            out["research_line"].append((id_, text))
    for id_, name, acronym, area, desc, model, md5, has in groups:
        text = group_text(name, acronym, area, desc, names_by_group.get(id_, []))
        if force or not has or model != tag or md5 != _md5(text):
            out["research_group"].append((id_, text))
    caps = conn.execute(
        "SELECT id, name, description, embedding_model, embedding_text_md5, embedding IS NOT NULL "
        "FROM capability ORDER BY id"
    ).fetchall()
    for id_, name, desc, model, md5, has in caps:
        text = capability_text(name, desc)
        if force or not has or model != tag or md5 != _md5(text):
            out["capability"].append((id_, text))
    return out


def embed(conn: psycopg.Connection, embedder: Embedder | None = None, force: bool = False) -> dict:
    tag = model_tag()
    todo = pending(conn, tag, force)
    report: dict = {"model": tag}
    for table, rows in todo.items():
        texts = [(i, t) for i, t in rows if t is not None]
        if texts and embedder is None:
            embedder = Embedder(variant="fp32")
        vectors = embedder.encode([t for _, t in texts], kind="passage") if texts else []
        with conn.transaction(), conn.cursor() as cur:
            cur.executemany(
                f"UPDATE {table} SET embedding = %s::extensions.vector, embedding_model = %s, "
                "embedding_text_md5 = %s WHERE id = %s",
                [(to_pgvector(v), tag, _md5(t), i) for (i, t), v in zip(texts, vectors, strict=True)],
            )
            cleared = [i for i, t in rows if t is None]
            if cleared:
                cur.execute(
                    f"UPDATE {table} SET embedding = NULL, embedding_model = NULL, embedding_text_md5 = NULL "
                    "WHERE id = ANY(%s)",
                    (cleared,),
                )
        total, with_emb = conn.execute(f"SELECT count(*), count(embedding) FROM {table}").fetchone()
        report[table] = {
            "calculados": len(texts),
            "vaciados": len(cleared),
            "con_embedding": with_emb,
            "total": total,
        }
    return report


def main(argv: list[str] | None = None) -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--database-url", default=os.environ.get("DATABASE_URL"))
    ap.add_argument("--force", action="store_true", help="recalcula todos los embeddings")
    args = ap.parse_args(argv)
    if not args.database_url:
        raise SystemExit("Falta DATABASE_URL")
    start = time.monotonic()
    with psycopg.connect(args.database_url) as conn:
        report = embed(conn, force=args.force)
    report["segundos"] = round(time.monotonic() - start, 1)
    print(json.dumps(report, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
