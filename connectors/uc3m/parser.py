"""Parser de grupos de investigación UC3M (fichas oficiales en uc3m.es, enlazadas con el Research
Portal VIVO). Funciones puras. Ver docs/fuentes/uc3m-research-portal.md."""

from __future__ import annotations

import re
import unicodedata
from urllib.parse import urljoin

from bs4 import BeautifulSoup

ORIGIN = "https://www.uc3m.es"


def _soup(html: str) -> BeautifulSoup:
    return BeautifulSoup(html, "lxml")


def _text(node) -> str:
    return " ".join(node.get_text(" ", strip=True).split()) if node else ""


def parse_area_links(html: str) -> list[str]:
    """Home de grupos: URLs absolutas de las páginas `ListadoCategorias/{idArea}/` (EN)."""
    soup = _soup(html)
    urls = {
        urljoin(ORIGIN, a["href"])
        for a in soup.find_all("a", href=True)
        if re.search(r"/GruposInvestigacion/en/ListadoCategorias/\d+/?", a["href"])
    }
    return sorted(urls)


def parse_group_links(html: str) -> dict[str, str]:
    """Página de área: {id_grupo_uc3m: url_absoluta_ficha} (solo fichas en inglés)."""
    out: dict[str, str] = {}
    for a in _soup(html).find_all("a", href=True):
        m = re.search(r"/GruposInvestigacion/en/Detalle/Organismo_C/(\d+)/", a["href"])
        if m:
            out.setdefault(m.group(1), urljoin(ORIGIN, a["href"]))
    return out


def _norm_person(name: str) -> frozenset[str]:
    """Bolsa de tokens sin acentos: 'González Benito, Francisco Javier' == 'Francisco Javier González Benito'."""
    s = unicodedata.normalize("NFKD", name.casefold())
    s = "".join(c for c in s if not unicodedata.combining(c))
    return frozenset(re.findall(r"[a-z]+", s))


_NUM = re.compile(r"^(\d+(?:\.\d+)*)\.?\s*(.*)$")


def _parse_lines(block) -> list[dict]:
    """Líneas de investigación. Maquetación habitual: <ul><li>. Alternativa: texto numerado en <p>/<br>
    ("1. Categoría" y debajo "1.1 Línea"): los títulos de primer nivel con hijos pasan a ser categoría."""
    if block is None:
        return []
    items = [_text(li) for li in block.select("li") if _text(li)]
    if items:
        return [{"name": t, "category": None} for t in items]
    for br in block.find_all("br"):
        br.replace_with("\n")
    h2 = block.find("h2")
    if h2:
        h2.extract()
    frags = [" ".join(f.split()) for f in block.get_text("\n").split("\n")]
    frags = [f for f in frags if f]
    parsed = []
    for f in frags:
        m = _NUM.match(f)
        parsed.append((m.group(1), m.group(2).strip()) if m and m.group(2) else (None, f))
    out, category = [], None
    for i, (num, text) in enumerate(parsed):
        nxt = parsed[i + 1][0] if i + 1 < len(parsed) else None
        if num and "." not in num and nxt and nxt.startswith(num + "."):
            category = text  # encabezado con sub-líneas
            continue
        if num and "." not in num:
            category = None
        out.append({"name": text, "category": category})
    return out


def parse_group_page(html: str) -> dict:
    soup = _soup(html)
    name = _text(soup.select_one(".contTitulo h1"))
    crumbs = soup.select(".contTitulo .migasPan li")
    area = _text(crumbs[1]) if len(crumbs) >= 3 else None

    head = _text(soup.select_one("dd.Responsable")) or None
    web = soup.select_one("dd.Web a[href]")

    lines = _parse_lines(soup.select_one(".LineasInvestigacion"))

    members = [_text(li) for li in soup.select(".MiembrosGrupo li") if _text(li)]
    head_key = _norm_person(head) if head else None
    people = []
    head_found = False
    for m in members:
        is_head = head_key is not None and _norm_person(m) == head_key
        head_found |= is_head
        people.append({"full_name": m, "role": "director" if is_head else "member"})
    if head and not head_found:
        people.append({"full_name": head, "role": "director"})

    vivo_id = None
    for a in soup.find_all("a", href=True):
        m = re.search(r"researchportal\.uc3m\.es/(?:individual|display)/(grp\d+)", a["href"])
        if m:
            vivo_id = m.group(1)
            break

    # El acrónimo suele venir entre paréntesis al final del nombre: "Software Engineering Lab (SEL-UC3M)"
    acronym = None
    m = re.search(r"\(([A-Za-z0-9][\w\-.]{1,20})\)\s*$", name)
    if m:
        acronym = m.group(1)

    return {
        "name": name,
        "acronym": acronym,
        "area": area,
        "website": urljoin(ORIGIN, web["href"].strip()) if web else None,  # a veces es relativa
        "lines": lines,
        "people": people,
        "vivo_id": vivo_id,
    }
