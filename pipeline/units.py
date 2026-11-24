"""Jerarquía de unidades organizativas desde los organigramas oficiales (SCRUM-137).

    uv run python -m pipeline.units                    # todas las universidades viables -> data/units/<CODE>.csv
    uv run python -m pipeline.units --only UGR UPM     # solo algunas
    DATABASE_URL=... uv run python -m pipeline.units --report [--out docs/calidad/unidades-<fecha>.md]

Cada universidad tiene un extractor que lee sus páginas oficiales de estructura (facultades y escuelas,
departamentos, institutos y centros) con el `PoliteClient` del proyecto (User-Agent propio, robots.txt,
rate limit). Salida versionada: `data/units/<CODE>.csv` con columnas
`name, type, parent_name, source_url, retrieved_at, method` (`method` = scraped | manual).

Regla: `parent_name` solo se rellena cuando la fuente oficial lo dice (p.ej. la UPM agrupa los departamentos
por Escuela; la UGR da la "Sede principal" de cada departamento; la UBU publica los departamentos de Derecho
dentro de la Facultad). En el resto, departamentos e institutos dependen de la universidad (padre vacío).
Un CSV con `method = manual` (curado a mano desde un listado oficial) no se sobrescribe al re-ejecutar.

La carga (upsert + resolución de padres + vínculo de grupos) está en `pipeline.load` (`load_units`).
"""

from __future__ import annotations

import argparse
import csv
import json
import logging
import os
import re
import unicodedata
from collections.abc import Callable
from dataclasses import dataclass
from datetime import UTC, date, datetime
from difflib import SequenceMatcher
from pathlib import Path
from urllib.parse import urljoin

from bs4 import BeautifulSoup

log = logging.getLogger(__name__)

ROOT = Path(__file__).resolve().parents[1]
UNITS_DIR = ROOT / "data" / "units"
CACHE_DIR = ROOT / "data" / "cache" / "units"
COLUMNS = ["name", "type", "parent_name", "source_url", "retrieved_at", "method"]
TYPES = {"faculty", "school", "department", "institute", "centre", "other"}

# Similitud mínima (difflib.SequenceMatcher.ratio sobre nombres normalizados) para vincular un grupo a una
# unidad cuando no hay coincidencia exacta. 0.92 tolera erratas/abreviaturas leves ("Quim." / "Química")
# sin confundir departamentos distintos con nombres parecidos ("Física Aplicada" vs "Física Teórica" = 0.73).
FUZZY_THRESHOLD = 0.92

# Universidades sin extractor y por qué (se documenta también en docs/fuentes/organigramas.md).
SKIPPED = {
    "ULE": "robots.txt de www.unileon.es excluye explícitamente a bots de IA (GPTBot, ClaudeBot, CCBot...): "
    "no se rastrea ni se cura a mano desde esa web.",
}


# -- normalización -------------------------------------------------------------------------------------------
_PREFIX = re.compile(
    r"^(departamento|departament|dpto\.?|dept\.?|department|seccion departamental)\s+"
    r"(de\s+(la\s+|los\s+|las\s+)?|d'|del\s+|of\s+)?"
)


def strip_accents(text: str) -> str:
    return "".join(c for c in unicodedata.normalize("NFKD", text) if not unicodedata.combining(c))


def normalize(name: str | None) -> str:
    """Nombre comparable: sin acentos ni mayúsculas, sin prefijo 'Departamento de'/'Dpto.'/'Departament de',
    sin comillas ni puntuación y con espacios simples."""
    if not name:
        return ""
    s = strip_accents(name).lower().replace("’", "'").replace("´", "'")
    s = " ".join(s.split())
    s = _PREFIX.sub("", s)
    s = re.sub(r"[\"“”«»().,;:]", " ", s)
    return " ".join(s.split())


def similarity(a: str, b: str) -> float:
    return SequenceMatcher(None, normalize(a), normalize(b)).ratio()


def clean(text: str) -> str:
    return " ".join(text.replace("\xa0", " ").split())


def unit_type(name: str) -> str:
    n = strip_accents(name).lower()
    for pat, t in (
        (r"\b(facultad|facultat|faculty)\b", "faculty"),
        (r"\b(escuela|escola|school)\b", "school"),
        (r"\b(departamento|departament|department|dpto)\b", "department"),
        (r"\b(instituto|institut|institute|i\.\s?u\.|i\.\s?i\.)", "institute"),
        (r"\b(centro|centre|center)\b", "centre"),
    ):
        if re.search(pat, n):
            return t
    return "other"


# -- modelo --------------------------------------------------------------------------------------------------
@dataclass
class Unit:
    name: str
    type: str
    parent_name: str | None = None
    source_url: str = ""


def _soup(html: str) -> BeautifulSoup:
    return BeautifulSoup(html, "html.parser")


def _main(soup: BeautifulSoup):
    return soup.find("main") or soup.body or soup


def _links(html: str, base: str, href_re: str, text_re: str = ".", scope_main: bool = True):
    """(texto, url absoluta) de los enlaces cuyo href y texto casan, sin repetir, en orden."""
    soup = _soup(html)
    root = _main(soup) if scope_main else soup
    seen, out = set(), []
    for a in root.find_all("a", href=True):
        text, href = clean(a.get_text(" ")), a["href"].strip()
        if not text or not re.search(href_re, href) or not re.search(text_re, text, re.I):
            continue
        if text in seen:
            continue
        seen.add(text)
        out.append((text, urljoin(base, href)))
    return out


# -- parsers por página (puros: HTML -> unidades; los prueba tests/test_units.py con fixtures reales) ---------
FAC_RE = r"^(Facultad|Facultat|Escuela|Escola)\b"


def parse_upv_centres(html: str, url: str) -> list[Unit]:
    return [Unit(t, unit_type(t), None, u) for t, u in _links(html, url, r"/entidades/[A-Z]+/index-es\.html$", FAC_RE)]


def parse_upv_departments(html: str, url: str) -> list[Unit]:
    out = []
    for t, u in _links(html, url, r"/entidades/D[A-Z]*/index-es\.html$", r"^Dpto\. "):
        out.append(Unit(re.sub(r"^Dpto\.\s*", "Departamento ", t), "department", None, u))
    return out


def parse_upv_institutes(text: str, url: str) -> list[Unit]:
    data = json.loads(text)
    return [
        Unit(clean(i["nombre"]), "institute", None, i.get("web") or url)
        for i in data.get("institutos", [])
        if i.get("tipo") in ("IUP", "IUM")
    ]


def _uv_table(html: str, url: str, kind: str) -> list[Unit]:
    out = []
    for td in _soup(html).select("td.subtitulo"):
        name = clean(td.get_text(" "))
        if not name or "adscrit" in name.lower():  # centros adscritos (privados/externos): no son de la UV
            continue
        t = unit_type(name) if kind != "department" else "department"
        if kind == "institute" and t not in ("institute", "centre"):
            t = "institute" if name.upper().startswith("ERI") or "Estructura de Recerca" in name else "centre"
        out.append(Unit(name, t, None, url))
    return out


def parse_uv_centres(html: str, url: str) -> list[Unit]:
    return _uv_table(html, url, "faculty")


def parse_uv_departments(html: str, url: str) -> list[Unit]:
    return _uv_table(html, url, "department")


def parse_uv_institutes(html: str, url: str) -> list[Unit]:
    return _uv_table(html, url, "institute")


def parse_uc3m_centres(html: str, url: str) -> list[Unit]:
    return [Unit(t, unit_type(t), None, u) for t, u in _links(html, url, r".", r"^(Facultad|Escuela Polit)")]


def parse_uc3m_departments(html: str, url: str) -> list[Unit]:
    return [
        Unit(t, "department", None, u)
        for t, u in _links(html, url, r"/Organismo_C/\d+/1371206569261/", scope_main=False)
    ]


def parse_ugr_centres(html: str, url: str) -> list[Unit]:
    return [Unit(t, unit_type(t), None, u) for t, u in _links(html, url, r"/entidades/(facultad|escuela)-", FAC_RE)]


def parse_ugr_departments(html: str, url: str) -> list[Unit]:
    return [Unit(t, "department", None, u) for t, u in _links(html, url, r"/entidades/departamento-", r"^Departamento")]


def parse_ugr_sede(html: str) -> str | None:
    """Ficha de entidad de la UGR: el texto que sigue a 'Sede Principal' (p.ej. 'Facultad de Ciencias')."""
    lines = [clean(x) for x in _main(_soup(html)).get_text("\n").split("\n")]
    lines = [x for x in lines if x]
    for i, line in enumerate(lines[:-1]):
        if line.lower() == "sede principal":
            return lines[i + 1]
    return None


def parse_ugr_institutes(html: str, url: str) -> list[Unit]:
    out = []
    for t, u in _links(html, url, r".", r"^(Instituto|Centro de Investigaci)"):
        out.append(Unit(t, unit_type(t), None, u))
    return out


def parse_upm_centres(html: str, url: str) -> list[Unit]:
    out = []
    for t, u in _links(html, url, r"prefmt=centros&fmt=detail", r"^(Escuela|Facultad|Instituto|Centro)"):
        if re.search(r"\. Edificio ", t):  # segunda sede de una misma escuela
            continue
        out.append(Unit(t, unit_type(t), None, u))
    return out


def parse_upm_departments(html: str, url: str) -> list[Unit]:
    """La página agrupa los departamentos bajo un <h2> con la Escuela a la que están adscritos. Un departamento
    que aparece bajo varias escuelas queda sin padre (no se elige uno arbitrariamente)."""
    root = _main(_soup(html))
    parents: dict[str, set[str]] = {}
    links: dict[str, str] = {}
    current = None
    for el in root.find_all(["h2", "a"]):
        if el.name == "h2":
            current = clean(el.get_text(" "))
            continue
        if not current or not el.find_parent(class_="panel-heading"):
            continue
        name = clean(el.get_text(" "))
        if not name:
            continue
        parents.setdefault(name, set()).add(current)
        links.setdefault(name, urljoin(url, el.get("href", "")))
    out = []
    for name, ps in parents.items():
        parent = next(iter(ps)) if len(ps) == 1 else None
        out.append(
            Unit(name, "department", parent if parent and unit_type(parent) in ("school", "faculty") else None, url)
        )
    return out


def parse_ua_centres(html: str, url: str) -> list[Unit]:
    return [Unit(t, unit_type(t), None, u) for t, u in _links(html, url, r"ua\.es", FAC_RE)]


def parse_ua_departments(html: str, url: str) -> list[Unit]:
    root = _main(_soup(html))
    out, seen = [], set()
    for li in root.select("li > a[href]"):
        t, h = clean(li.get_text(" ")), li["href"]
        if (
            not t
            or t in seen
            or "ua-organizacion" in h
            or "vuala" in h
            or not re.match(r"https?://[a-z0-9-]+\.ua\.es", h)
        ):
            continue
        seen.add(t)
        out.append(Unit(t, "department", None, h))
    return out


def parse_ua_institutes(html: str, url: str) -> list[Unit]:
    return [Unit(t, "institute", None, u) for t, u in _links(html, url, r".", r"^I\.\s?(U\.|I\.|Multidisciplinar)")]


def parse_unirioja_centres(html: str, url: str) -> list[Unit]:
    return [
        Unit(t, unit_type(t), None, u)
        for t, u in _links(html, url, r"/facultades-escuelas-y-centros/(facultad|escuela)-[^/]+/?$", FAC_RE, False)
    ]


def parse_unirioja_departments(html: str, url: str) -> list[Unit]:
    return [
        Unit(t, "department", None, u)
        for t, u in _links(html, url, r"/departamentos/departamento-[^/]+/?$", r"^Departamento", False)
    ]


def parse_unirioja_institutes(html: str, url: str) -> list[Unit]:
    return [
        Unit(t, unit_type(t), None, u)
        for t, u in _links(
            html, url, r".", r"^(Instituto|Centro) de Investigaci|^Instituto de Ciencias de la Vid", False
        )
    ]


def parse_uah_centres(html: str, url: str) -> list[Unit]:
    return [Unit(t, unit_type(t), None, u) for t, u in _links(html, url, r"/facultades-y-escuelas/[^/]+/?$", FAC_RE)]


def parse_uah_departments(html: str, url: str) -> list[Unit]:
    return [Unit(t, "department", None, u) for t, u in _links(html, url, r"/departamentos/[^/]+/?$")]


def parse_ubu_centres(html: str, url: str) -> list[Unit]:
    return [Unit(t, unit_type(t), None, u) for t, u in _links(html, url, r"^/(facultad|escuela)-[^/]+$", FAC_RE)]


def parse_ubu_departments(html: str, url: str) -> list[Unit]:
    """Departamentos de la UBU. Los que la web publica dentro de una facultad
    (/facultad-de-derecho/.../departamentos-y-areas/...) se cuelgan de esa facultad."""
    out = []
    for t, u in _links(html, url, r"departamento-"):
        m = re.search(r"ubu\.es/(facultad-[^/]+|escuela-[^/]+)/.*departamentos", u)
        parent = None
        if m:
            parent = m.group(1).replace("-", " ").capitalize().replace(" de ", " de ")
        out.append(Unit(t, "department", parent, u))
    return out


def parse_ubu_institutes(html: str, url: str) -> list[Unit]:
    return [Unit(t, "institute", None, u) for t, u in _links(html, url, r"^/instituto-", r"^Instituto")]


# -- catálogo de fuentes -------------------------------------------------------------------------------------
Parser = Callable[[str, str], list[Unit]]
SOURCES: dict[str, list[tuple[str, Parser]]] = {
    "UPV": [
        ("https://www.upv.es/organizacion/escuelas-facultades/index-es.html", parse_upv_centres),
        ("https://www.upv.es/organizacion/departamentos/index-es.html", parse_upv_departments),
        ("https://www.upv.es/courses/institutos-es.json", parse_upv_institutes),
    ],
    "UV": [
        ("https://www.uv.es/uvweb/universitat/ca/directori/facultats-escoles-1285846794920.html", parse_uv_centres),
        ("https://www.uv.es/uvweb/universitat/ca/directori/departaments-1285846794927.html", parse_uv_departments),
        (
            "https://www.uv.es/uvweb/universitat/ca/directori/instituts-investigacio-eris-1285846795127.html",
            parse_uv_institutes,
        ),
    ],
    "UC3M": [
        ("https://www.uc3m.es/conocenos/centros", parse_uc3m_centres),
        ("https://www.uc3m.es/conocenos/departamentos", parse_uc3m_departments),
    ],
    "UGR": [
        ("https://www.ugr.es/universidad/organizacion/facultades-escuelas", parse_ugr_centres),
        ("https://www.ugr.es/universidad/organizacion/departamentos", parse_ugr_departments),
        ("https://www.ugr.es/universidad/organizacion/institutos-y-centros-de-investigacion", parse_ugr_institutes),
    ],
    "UPM": [
        ("https://www.upm.es/UPM/Centros", parse_upm_centres),
        ("https://www.upm.es/UPM/Departamentos", parse_upm_departments),
    ],
    "UA": [
        ("https://web.ua.es/es/ua-organizacion/centros.html", parse_ua_centres),
        ("https://web.ua.es/es/ua-organizacion/departamentos.html", parse_ua_departments),
        ("https://web.ua.es/es/ua-organizacion/institutos.html", parse_ua_institutes),
    ],
    "UNIRIOJA": [
        ("https://www.unirioja.es/facultades-escuelas-y-centros/", parse_unirioja_centres),
        ("https://www.unirioja.es/departamentos/", parse_unirioja_departments),
        (
            "https://www.unirioja.es/administracion-y-servicios/servicio-de-gestion-de-la-investigacion/"
            "institutos-y-centros-de-investigacion/",
            parse_unirioja_institutes,
        ),
    ],
    "UAH": [
        (
            "https://www.uah.es/es/conoce-la-uah/campus-centros-y-departamentos/facultades-y-escuelas/",
            parse_uah_centres,
        ),
        ("https://www.uah.es/es/conoce-la-uah/campus-centros-y-departamentos/departamentos/", parse_uah_departments),
    ],
    "UBU": [
        (
            "https://www.ubu.es/la-universidad/organizacion/centros-y-departamentos/facultades-y-escuelas-universitarias",
            parse_ubu_centres,
        ),
        ("https://www.ubu.es/la-universidad/organizacion/centros-y-departamentos/departamentos", parse_ubu_departments),
        ("https://www.ubu.es/la-universidad/organizacion/centros-y-departamentos/institutos", parse_ubu_institutes),
    ],
}


def resolve_parents(units: list[Unit]) -> list[Unit]:
    """Deduplica por nombre normalizado y ajusta `parent_name` al nombre exacto de una unidad de la lista
    (comparando normalizado). Un padre que no está en la lista o no es facultad/escuela se descarta."""
    by_norm: dict[str, Unit] = {}
    for u in units:
        by_norm.setdefault(normalize(u.name), u)
    centres = {k: u for k, u in by_norm.items() if u.type in ("faculty", "school")}
    out = []
    for u in by_norm.values():
        if u.parent_name:
            p = centres.get(normalize(u.parent_name))
            if p is None:  # p.ej. sede = "Edificio Politécnico" o un nombre ligeramente distinto
                best = max(centres.values(), key=lambda c: similarity(c.name, u.parent_name), default=None)
                p = best if best and similarity(best.name, u.parent_name) >= FUZZY_THRESHOLD else None
            u.parent_name = p.name if p and p is not u else None
        out.append(u)
    return out


def extract(code: str, client) -> list[Unit]:
    units: list[Unit] = []
    for url, parser in SOURCES[code]:
        try:
            html = client.get_html(url)
        except Exception as exc:  # una página caída no tumba el resto
            log.warning("[%s] %s: %s", code, url, exc)
            continue
        found = parser(html, url)
        log.info("[%s] %d unidades en %s", code, len(found), url)
        units += found
    if code == "UGR":  # la ficha de cada departamento da su "Sede principal" (facultad/escuela)
        for u in units:
            if u.type == "department":
                try:
                    u.parent_name = parse_ugr_sede(client.get_html(u.source_url))
                except Exception as exc:
                    log.warning("[UGR] %s: %s", u.source_url, exc)
    return resolve_parents(units)


def write_csv(code: str, units: list[Unit], retrieved_at: str, out_dir: Path = UNITS_DIR) -> Path:
    out_dir.mkdir(parents=True, exist_ok=True)
    path = out_dir / f"{code}.csv"
    with path.open("w", encoding="utf-8", newline="") as fh:
        w = csv.writer(fh, lineterminator="\n")
        w.writerow(COLUMNS)
        for u in sorted(
            units,
            key=lambda u: (["faculty", "school", "department", "institute", "centre", "other"].index(u.type), u.name),
        ):
            w.writerow([u.name, u.type, u.parent_name or "", u.source_url, retrieved_at, "scraped"])
    return path


def read_csv(path: Path) -> list[dict]:
    with path.open(encoding="utf-8", newline="") as fh:
        rows = list(csv.DictReader(fh))
    for r in rows:
        if r.get("type") not in TYPES:
            raise ValueError(f"{path.name}: tipo no válido {r.get('type')!r} en {r.get('name')!r}")
    return rows


def is_manual(path: Path) -> bool:
    return path.exists() and any(r.get("method") == "manual" for r in read_csv(path))


# -- informe de cobertura ------------------------------------------------------------------------------------
COVERAGE_SQL = """
    SELECT u.code,
        (SELECT count(*) FROM organizational_unit ou WHERE ou.university_id = u.id) AS units,
        (SELECT count(*) FROM organizational_unit ou WHERE ou.university_id = u.id
            AND ou.parent_unit_id IS NOT NULL) AS with_parent,
        (SELECT count(*) FROM organizational_unit ou WHERE ou.university_id = u.id
            AND ou.type = 'department') AS departments,
        (SELECT count(*) FROM organizational_unit ou WHERE ou.university_id = u.id
            AND ou.type = 'department' AND ou.parent_unit_id IS NOT NULL) AS dept_with_parent,
        (SELECT count(*) FROM research_group g WHERE g.university_id = u.id AND g.active) AS groups,
        (SELECT count(*) FROM research_group g WHERE g.university_id = u.id AND g.active
            AND g.unit_id IS NOT NULL) AS linked,
        (SELECT count(*) FROM research_group g WHERE g.university_id = u.id AND g.active
            AND nullif(btrim(g.parent_unit), '') IS NOT NULL) AS with_parent_text
    FROM university u ORDER BY u.code"""


def _pct(a: int, b: int) -> str:
    return f"{100 * a / b:.0f} %" if b else "—"


def coverage(conn) -> list[dict]:
    with conn.cursor() as cur:
        cur.execute(COVERAGE_SQL)
        cols = [d.name for d in cur.description]
        return [dict(zip(cols, r, strict=True)) for r in cur.fetchall()]


def csv_coverage(units_dir: Path = UNITS_DIR) -> list[str]:
    """Tabla Markdown de los CSV versionados (no necesita BD): unidades y % con padre por universidad."""
    lines = [
        "## Dataset `data/units/` (organigramas oficiales)",
        "",
        "| Universidad | Unidades | Facultades/escuelas | Departamentos | Institutos/centros | Con padre | Método |",
        "|---|---:|---:|---:|---:|---:|---|",
    ]
    for path in sorted(units_dir.glob("*.csv")):
        rows = read_csv(path)
        n = len(rows)
        fac = sum(r["type"] in ("faculty", "school") for r in rows)
        dep = sum(r["type"] == "department" for r in rows)
        par = sum(bool(r["parent_name"]) for r in rows)
        methods = ", ".join(sorted({r["method"] for r in rows}))
        lines.append(f"| {path.stem} | {n} | {fac} | {dep} | {n - fac - dep} | {par} ({_pct(par, n)}) | {methods} |")
    for code, why in SKIPPED.items():
        lines.append(f"| {code} | — | — | — | — | — | no disponible: {why} |")
    return lines + ["", "## Base de datos (tras `pipeline.load`)", ""]


def report_markdown(rows: list[dict], day: str) -> str:
    lines = [
        f"# Cobertura de unidades organizativas — {day} (SCRUM-137)",
        "",
        "Generado con `python -m pipeline.units --report`. *Unidades con padre*: facultad/escuela resuelta desde el",
        "organigrama oficial; en muchas universidades los departamentos dependen directamente de la universidad y",
        "el padre vacío es lo correcto (ver docs/fuentes/organigramas.md). *Grupos vinculados*: grupos activos con",
        f"`unit_id` (por `parent_unit` o, en estructuras, por su propio nombre; umbral de similitud "
        f"{FUZZY_THRESHOLD}).",
        "",
        *csv_coverage(),
        "| Universidad | Unidades | Con padre | Deptos. con padre | Grupos activos | Con `parent_unit` | Vinculados |",
        "|---|---:|---:|---:|---:|---:|---:|",
    ]
    for r in rows:
        lines.append(
            f"| {r['code']} | {r['units']} | {r['with_parent']} ({_pct(r['with_parent'], r['units'])}) "
            f"| {r['dept_with_parent']}/{r['departments']} ({_pct(r['dept_with_parent'], r['departments'])}) "
            f"| {r['groups']} | {r['with_parent_text']} | {r['linked']} ({_pct(r['linked'], r['groups'])}) |"
        )
    return "\n".join(lines) + "\n"


def main(argv: list[str] | None = None) -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--only", nargs="+", metavar="CODE", help="universidades (por defecto, todas las viables)")
    ap.add_argument("--report", action="store_true", help="informe de cobertura desde la BD (no rastrea)")
    ap.add_argument("--out", type=Path, help="con --report: escribe también el informe en Markdown")
    ap.add_argument("--database-url", default=os.environ.get("DATABASE_URL"))
    ap.add_argument("--no-cache", action="store_true", help="no reutiliza el HTML de data/cache/units")
    args = ap.parse_args(argv)
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")

    if args.report:
        import psycopg

        if not args.database_url:
            raise SystemExit("Falta DATABASE_URL")
        with psycopg.connect(args.database_url) as conn:
            md = report_markdown(coverage(conn), date.today().isoformat())
        print(md)
        if args.out:
            args.out.parent.mkdir(parents=True, exist_ok=True)
            args.out.write_text(md, encoding="utf-8")
        return

    from connectors.http import PoliteClient

    codes = [c.upper() for c in (args.only or SOURCES)]
    retrieved_at = datetime.now(UTC).replace(microsecond=0).isoformat()
    cache = None if args.no_cache else CACHE_DIR / date.today().isoformat()
    with PoliteClient(min_interval=1.5, cache_dir=cache) as client:
        for code in codes:
            if code in SKIPPED:
                log.warning("[%s] se omite: %s", code, SKIPPED[code])
                continue
            path = UNITS_DIR / f"{code}.csv"
            if is_manual(path):
                log.info("[%s] CSV curado a mano (method=manual): no se sobrescribe", code)
                continue
            units = extract(code, client)
            if not units:
                log.warning("[%s] sin unidades: se conserva el CSV anterior", code)
                continue
            write_csv(code, units, retrieved_at)
            n_parent = sum(1 for u in units if u.parent_name)
            print(f"{code}: {len(units)} unidades, {n_parent} con padre -> {path.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
