"""Parser de la Oferta I+D+i de la UGR (funciones puras). Ver docs/fuentes/ugr.md."""

from __future__ import annotations

import csv
import io
import re
from urllib.parse import urljoin, urlsplit

from bs4 import BeautifulSoup

BASE = "https://ofertaimasd.ugr.es"

# Enlaces de la portada con forma de sección que no son sectores/áreas
NON_SECTIONS = {"advanced-search", "faq", "link", "rss", "media", "cms"}

# Áreas PAIDI (prefijo del código de grupo)
PAIDI_AREAS = {
    "AGR": "Agroalimentación",
    "BIO": "Biología y Biotecnología",
    "CTS": "Ciencias y Tecnologías de la Salud",
    "FQM": "Física, Química y Matemáticas",
    "HUM": "Humanidades",
    "RNM": "Recursos Naturales y Medio Ambiente",
    "SEJ": "Ciencias Sociales, Económicas y Jurídicas",
    "TEP": "Tecnologías de la Producción",
    "TIC": "Tecnologías de la Información y las Comunicaciones",
}

GROUP_PATH = re.compile(r"^/([a-z0-9-]+)/grupos-de-investigacion/([a-z0-9-]+)/?$")
LINE_PATH = re.compile(r"/lineas-de-investigacion/([a-z0-9-]+)/?$")
CODE_TITLE = re.compile(r"^\s*([A-Z]{2,4})\s*-?\s*(\d{1,4})\s*[:.-]?\s+(.+)$")
LINES_INTRO = re.compile(r"^(sus |las )?l[ií]neas de investigaci[oó]n", re.I)


def _soup(html: str) -> BeautifulSoup:
    return BeautifulSoup(html, "lxml")


def _text(node) -> str:
    return " ".join(node.get_text(" ", strip=True).split()) if node else ""


def parse_sections(html: str, *, areas_only: bool = True) -> list[str]:
    """Portada: URLs de los listados de grupos por sección (`/{seccion}/grupos-de-investigacion/`).

    Por defecto solo las 9 áreas PAIDI: los listados de sectores repiten los mismos grupos y
    son muy lentos (timeouts de >30 s).
    """
    areas = {k.lower() for k in PAIDI_AREAS}
    out = set()
    for a in _soup(html).find_all("a", href=True):
        m = re.fullmatch(r"/([a-z0-9-]+)/", a["href"])
        if m and m.group(1) not in NON_SECTIONS and (not areas_only or m.group(1) in areas):
            out.add(f"{BASE}/{m.group(1)}/grupos-de-investigacion/")
    return sorted(out)


def parse_listing(html: str) -> tuple[dict[str, str], bool]:
    """Listado paginado: ({id_grupo (slug): url_ficha}, hay_pagina_siguiente)."""
    soup = _soup(html)
    groups: dict[str, str] = {}
    for a in soup.select("a.contentLink[href]"):
        path = urlsplit(urljoin(BASE, a["href"])).path
        m = GROUP_PATH.match(path)
        if m:
            groups.setdefault(m.group(2), BASE + path)
    return groups, soup.select_one(".pagination a.next[href]") is not None


def split_title(title: str) -> tuple[str, str | None]:
    """'TIC-216: Grupo de ...' -> ('Grupo de ...', 'TIC-216')."""
    m = CODE_TITLE.match(title)
    if m:
        return m.group(3).strip(), f"{m.group(1)}-{int(m.group(2)):03d}"
    return title.strip(), None


def parse_group_page(html: str) -> dict:
    soup = _soup(html)
    name, code = split_title(_text(soup.select_one("#content-title h1")))
    body = soup.select_one(".contentShortDescription")

    lines: list[dict] = []
    desc_parts: list[str] = []
    if body is not None:
        for a in body.find_all("a", href=True):
            m = LINE_PATH.search(a["href"])
            if m and _text(a):
                lines.append({"name": _text(a).rstrip(". "), "description": None, "external_id": m.group(1)})
        for p in body.find_all(["p", "li"]):
            t = _text(p)
            if not t or LINES_INTRO.match(t) or p.find_parent(["p", "li"]):
                continue
            if any(LINE_PATH.search(a["href"]) for a in p.find_all("a", href=True)):
                continue
            desc_parts.append(t)
        if not desc_parts and not lines:
            desc_parts = [_text(body)]

    return {
        "name": name,
        "code": code,
        "area": PAIDI_AREAS.get(code.split("-")[0]) if code else None,
        "description": "\n".join(p for p in desc_parts if p) or None,
        "lines": lines,
    }


# Responsables de los grupos PAIDI: datos abiertos de la UGR (ODC-By), ver docs/fuentes/ugr.md (SCRUM-144).
DIRECTORS_CSV_URL = (
    "https://opendata.ugr.es/dataset/e1975e32-6bdc-4341-9c1c-b7701cf41f84/resource/"
    "e63845da-0f5d-424e-90db-27b090f37cf6/download/listadodegruposdeinvestigacionugrpertenecientesalpaidi.csv"
)
CSV_CODE = re.compile(r"^\s*([A-Z]{2,4})\s*-?\s*(\d{1,4})\s*$")


def decode_csv(raw: bytes) -> str:
    """El CSV no declara charset: UTF-8 si es válido, si no Latin-1 (el caso real)."""
    try:
        return raw.decode("utf-8-sig")
    except UnicodeDecodeError:
        return raw.decode("latin-1")


def _person_name(*parts: str) -> str:
    """'FRANCISCO J', 'GAMIZ', 'PEREZ' -> 'Francisco J Gamiz Perez' (las partículas en minúscula)."""
    words = " ".join(p for p in parts if p).split()
    return " ".join(w.lower() if w.lower() in {"de", "del", "la", "las", "los", "y", "e"} else w.capitalize()
                    for w in words)  # fmt: skip


def parse_directors(csv_text: str) -> dict[str, str]:
    """CSV de grupos PAIDI -> {código normalizado (TIC-216): nombre del responsable}. No se guarda el email."""
    out: dict[str, str] = {}
    for row in csv.DictReader(io.StringIO(csv_text)):
        row = {(k or "").strip().upper(): (v or "").strip() for k, v in row.items()}
        m = CSV_CODE.match(row.get("CODIGO", ""))
        name = _person_name(row.get("NOMBRE", ""), row.get("APELLIDO1", ""), row.get("APELLIDO2", ""))
        if m and name:
            out.setdefault(f"{m.group(1)}-{int(m.group(2)):03d}", name)
    return out
