"""Palabras clave de las líneas de investigación (SCRUM-129).

Para cada universidad se calcula un TF-IDF sobre nombre + descripción de sus líneas (el nombre pesa doble) y se
guardan los 8 términos más característicos de cada línea en `research_line.keywords`. Sin stopwords es/ca/en, sin
números ni palabras de menos de 4 letras. Lo llama `pipeline.load` tras cargar las líneas; también se puede lanzar
solo:

    DATABASE_URL=postgresql://... uv run python -m pipeline.keywords
"""

from __future__ import annotations

import math
import os
import re
import unicodedata
from collections import Counter

MAX_KEYWORDS = 8

STOPWORDS = set(
    """
    a al algo algunas algunos ante antes como con contra cual cuando de del desde donde dos el ella ellas ellos en
    entre era es esa esas ese eso esos esta estas este esto estos fue han hasta hay la las le les lo los mas me mi
    muy no nos o otra otras otro otros para pero por que se ser si sin sobre su sus tambien tanto te tiene tienen
    todo todos tras tu un una uno unos y ya asi cada mismo misma mediante segun etc traves partir puede pueden
    estudio estudios analisis desarrollo aplicacion aplicaciones investigacion linea lineas grupo nuevos nuevas
    tecnicas metodos sistemas sistema diseno area areas tipo base basado basada uso
    amb als aquest aquesta aquests aquestes aixo dels els entre esta estan han havia hi ho la les lo mes molt nos
    pel pels per perque pot poden que seu seus seva seves son tambe una uns unes recerca estudi desenvolupament
    the and for with from into onto that this these those are was were been being have has had its their our your
    which who whom whose what when where why how not but also such than then them they there over under using use
    based new study studies analysis development research line lines group applications application methods
    systems system design
    """.split()
)

_WORD = re.compile(r"[a-zñç]{4,}")


def tokens(text: str | None) -> list[str]:
    """Palabras normalizadas (sin acentos) y sin stopwords."""
    t = unicodedata.normalize("NFKD", (text or "").lower())
    t = "".join(c for c in t if not unicodedata.combining(c))
    return [w for w in _WORD.findall(t) if w not in STOPWORDS]


def extract_keywords(docs: list[tuple[str, str | None]], k: int = MAX_KEYWORDS) -> list[list[str]]:
    """docs = [(nombre, descripción)] de una misma universidad → términos clave de cada uno, por TF-IDF."""
    bags = [Counter(tokens(name) * 2 + tokens(desc)) for name, desc in docs]
    n = len(bags)
    df: Counter[str] = Counter()
    for bag in bags:
        df.update(bag.keys())
    out: list[list[str]] = []
    for bag in bags:
        total = sum(bag.values()) or 1
        scored = sorted(((tf / total) * (math.log((1 + n) / (1 + df[w])) + 1), w) for w, tf in bag.items())
        out.append([w for _, w in sorted(scored, key=lambda x: (-x[0], x[1]))[:k]])
    return out


def update_keywords(cur, university_codes: list[str] | None = None) -> int:
    """Recalcula `research_line.keywords` de las universidades indicadas (todas si None). Devuelve líneas cambiadas."""
    sql = (
        "SELECT u.code, l.id, l.name, l.description, l.keywords FROM research_line l "
        "JOIN research_group g ON g.id = l.group_id JOIN university u ON u.id = g.university_id"
    )
    params: tuple = ()
    if university_codes:
        sql += " WHERE u.code = ANY(%s::text[])"
        params = (list(university_codes),)
    cur.execute(sql + " ORDER BY u.code, l.id", params)
    by_univ: dict[str, list[tuple]] = {}
    for code, lid, name, desc, current in cur.fetchall():
        by_univ.setdefault(code, []).append((lid, name, desc, list(current or [])))
    changes: list[tuple[list[str], int]] = []
    for rows in by_univ.values():
        kws = extract_keywords([(r[1], r[2]) for r in rows])
        changes += [(kw, r[0]) for r, kw in zip(rows, kws, strict=True) if kw != r[3]]
    if changes:
        cur.executemany("UPDATE research_line SET keywords = %s WHERE id = %s", changes)
    return len(changes)


def main() -> None:
    import psycopg

    url = os.environ.get("DATABASE_URL")
    if not url:
        raise SystemExit("Falta DATABASE_URL")
    with psycopg.connect(url) as conn, conn.cursor() as cur:
        print(f"Líneas actualizadas: {update_keywords(cur)}")


if __name__ == "__main__":
    main()
