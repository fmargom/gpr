"""Parser de la Oferta Científico-Tecnológica de la UV (funciones puras). Ver docs/fuentes/uv-oct.md."""

from __future__ import annotations

import re
from urllib.parse import parse_qs, urlsplit

from bs4 import BeautifulSoup

BASE = "https://www.uv.es/oferta-cientific-tecnologica/ca/grups-investigacio"

# Secciones de pertenencia al grupo -> rol del modelo (lista blanca). Otras secciones con
# tarjetas de persona, como "Persones de contacte", NO son pertenencia y se ignoran.
PEOPLE_SECTIONS = {
    "direcció": "director",
    "col·laboradors/es": "collaborator",
    "membres": "member",
    "integrants": "member",
    "investigadors/es": "member",
}


def _soup(html: str) -> BeautifulSoup:
    return BeautifulSoup(html, "lxml")


def _text(node) -> str:
    return " ".join(node.get_text(" ", strip=True).split()) if node else ""


def parse_subarea_links(html: str) -> list[str]:
    """Índice o página de área: URLs de subáreas `.../grups-investigacio/{area}/{subarea}.html`."""
    pat = re.compile(re.escape(BASE) + r"/[a-z0-9-]+/[a-z0-9-]+\.html$")
    return sorted({a["href"] for a in _soup(html).find_all("a", href=True) if pat.match(a["href"])})


def parse_group_links(html: str) -> dict[str, str]:
    """Página de subárea: {id_grupo: url_ficha}."""
    out: dict[str, str] = {}
    for a in _soup(html).find_all("a", href=True):
        href = a["href"]
        if "GrupsInves.html" in href:
            gid = parse_qs(urlsplit(href).query).get("id", [None])[0]
            if gid:
                out.setdefault(gid, href)
    return out


def _split_name_acronym(title: str) -> tuple[str, str | None]:
    # "Grup Interacció humà-robot - HRI" -> ("Grup Interacció humà-robot", "HRI")
    m = re.match(r"^(.*\S)\s+-\s+([^\s-][^-]{0,30})$", title)
    if m and " " not in m.group(2).strip():
        return m.group(1).strip(), m.group(2).strip()
    return title, None


def parse_group_page(html: str) -> dict:
    soup = _soup(html)
    title = _text(soup.select_one("#menu-cuatro-nivel h2.titulo-alternatiu"))
    name, acronym = _split_name_acronym(title)

    area = subarea = None
    h = soup.find(string=re.compile(r"GRUPS D'INVESTIGACIÓ\s*>"))
    if h:
        parts = [p.strip() for p in str(h).split(">")]
        if len(parts) >= 3:
            area, subarea = parts[1].capitalize(), parts[2]

    description = None
    lines: list[dict] = []
    people: list[dict] = []
    ignored_people_sections: list[str] = []

    for block in soup.select("div.oct-detall-content"):
        titol = _text(block.select_one(".titol")).casefold()
        if titol == "descripció":
            title_node = block.select_one(".titol")
            title_node.extract()
            description = "\n".join(_text(p) for p in block.find_all("p") if _text(p)) or _text(block)
        elif titol == "línies d'investigació":
            for li in block.select("li"):
                a = li.find("a", href=True)
                if not a:
                    continue
                lid = parse_qs(urlsplit(a["href"]).query).get("id", [None])[0]
                p = li.find("p")
                lines.append({"name": _text(a), "description": _text(p) or None, "external_id": lid})
        elif titol in PEOPLE_SECTIONS:
            role = PEOPLE_SECTIONS[titol]
            for card in block.select(".contacte-card"):
                items = card.select("ul li")
                full_name = _text(card.select_one(".contacte-name"))
                if not full_name:
                    continue
                position = next((_text(li) for li in items if "contacte-name" not in (li.get("class") or [])), None)
                link = card.select_one("a.contacte-link[href]")
                pid = parse_qs(urlsplit(link["href"]).query).get("p2", [None])[0] if link else None
                # Los emails (mailto:) se ignoran a propósito (decisión D-13).
                people.append(
                    {
                        "full_name": full_name,
                        "role": role,
                        "position": position,
                        "external_id": pid,
                        "profile_url": link["href"] if link else None,
                    }
                )
        elif block.select(".contacte-card"):
            ignored_people_sections.append(titol)

    return {
        "name": name,
        "acronym": acronym,
        "area": area,
        "subarea": subarea,
        "description": description,
        "lines": lines,
        "people": people,
        "ignored_people_sections": ignored_people_sections,
    }
