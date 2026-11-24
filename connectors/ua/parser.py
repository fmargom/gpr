"""Parser del catálogo de grupos de la Universidad de Alicante (funciones puras). Ver docs/fuentes/ua.md.

Fuentes:
- innoua.ua.es/es/actividad-investigadora/{sector}: listado de grupos por sector (enlaces a la ficha).
- cvnet.cpd.ua.es/curriculum-breve/grp/es/{slug}/{id}: ficha del grupo (datos generales + líneas).
- POST cvnet.cpd.ua.es/Curriculum-breve/Grp/DevuelveInvestigadores: fragmento HTML con el personal.
"""

from __future__ import annotations

import re
from urllib.parse import urljoin

from bs4 import BeautifulSoup

INNOUA = "https://innoua.ua.es"
GROUP_URL_RE = re.compile(r"^https?://cvnet\.cpd\.ua\.es/curriculum-breve/grp/es/[^/]+/(\d+)/?$")

# Secciones (h2) del fragmento de personal -> rol del modelo
PEOPLE_SECTIONS = {
    "personal docente e investigador": "member",
    "personal investigador": "member",
    "personal colaborador": "collaborator",
}


def _soup(html: str) -> BeautifulSoup:
    return BeautifulSoup(html, "lxml")


def _text(node) -> str:
    return " ".join(node.get_text(" ", strip=True).split()) if node else ""


def parse_sector_links(html: str) -> list[str]:
    """Portada de "actividad investigadora": URLs absolutas de los listados por sector."""
    pat = re.compile(r"^/es/actividad-investigadora/[^/]+-\d+$")
    return sorted({urljoin(INNOUA, a["href"]) for a in _soup(html).find_all("a", href=True) if pat.match(a["href"])})


def parse_group_links(html: str) -> dict[str, str]:
    """Listado de un sector: {id_grupo: url_ficha}."""
    out: dict[str, str] = {}
    for a in _soup(html).find_all("a", href=True):
        m = GROUP_URL_RE.match(a["href"].strip())
        if m:
            out.setdefault(m.group(1), a["href"].strip())
    return out


def _split_name_acronym(title: str) -> tuple[str, str | None]:
    # "Grupo de Óptica y Percepción Visual (GOPV)" -> ("Grupo de Óptica y Percepción Visual", "GOPV")
    m = re.match(r"^(.*\S)\s*\(([^()]{1,30})\)$", title)
    if m and " " not in m.group(2).strip():
        return m.group(1).strip(), m.group(2).strip()
    return title, None


def _general_field(soup: BeautifulSoup, label: str):
    """Nodo valor de una fila "Datos generales" (<strong>Label:</strong> | <div>valor</div>)."""
    for strong in soup.find_all("strong"):
        if _text(strong).casefold() == label.casefold():
            row = strong.find_parent("div", class_="row")
            cols = row.find_all("div", recursive=False) if row else []
            return cols[1] if len(cols) > 1 else None
    return None


_BULLET = re.compile(r"(?:^|\s)[*•\-–]\s+")
_TRAILING_HEADING = re.compile(r"\s+[A-ZÁÉÍÓÚÑÜÇ][A-ZÁÉÍÓÚÑÜÇ ]{3,}$")
MAX_CAPABILITY_NAME = 200


def split_services(text: str | None) -> list[dict]:
    """SCRUM-128: "Servicios que ofrecen" -> una capacidad (`service`) por viñeta ("* …" o "- …").

    Los encabezados en mayúsculas ("ÓPTICA VISUAL") se descartan. Si el texto es largo, el nombre es su primera
    frase (máx. 200 caracteres) y el texto completo va a la descripción.
    """
    out: list[dict] = []
    for item in _BULLET.split(text or ""):
        item = _TRAILING_HEADING.sub("", item.strip()).strip()
        if len(item) < 15 or item.isupper():
            continue
        name = item
        if len(item) > MAX_CAPABILITY_NAME:
            first = item.split(". ", 1)[0]
            name = first if len(first) <= MAX_CAPABILITY_NAME else item[:MAX_CAPABILITY_NAME].rsplit(" ", 1)[0] + "…"
        out.append({"name": name.rstrip("."), "description": item if name != item else None, "kind": "service"})
    return out


def parse_group_page(html: str) -> dict:
    soup = _soup(html)
    title = _text(soup.select_one("#jsTxtSitio"))
    name, acronym = _split_name_acronym(title)

    area = _text(_general_field(soup, "Área de conocimiento:")) or None
    web = _general_field(soup, "Web:")
    web_a = web.find("a", href=True) if web else None
    website = web_a["href"].strip() if web_a and web_a["href"].startswith("http") else None
    if website and "cvnet.cpd.ua.es/curriculum-breve" in website:  # enlace vacío a la propia ficha
        website = None

    lines: list[dict] = []
    tab = soup.find(id="lineas")
    for li in tab.select("ul li") if tab else []:
        lname = _text(li.find("strong"))
        if lname:
            lines.append({"name": lname, "description": _text(li.find("span")) or None})

    # "Servicios que ofrecen" es el único texto descriptivo de la ficha
    description = None
    cap = soup.find(id="capacidades")
    if cap:
        # El HTML anida <p> dentro de <p>: se recoge el texto hasta el siguiente <h2>
        parts = []
        for sib in cap.find_next_siblings():
            if sib.name == "h2":
                break
            if sib.name == "p" and not sib.select_one("a.topIcon"):
                parts.append(_text(sib))
        description = " ".join(p for p in parts if p) or None
        if description and description.casefold() == "sin datos.":
            description = None

    return {
        "name": name,
        "acronym": acronym,
        "area": area,
        "website": website,
        "description": description,
        "lines": lines,
        "capabilities": split_services(description),
    }


def parse_people(html: str) -> list[dict]:
    """Fragmento de DevuelveInvestigadores. Se ignora a propósito el bloque inicial de checkboxes
    (incluye identificadores personales) y solo se leen las secciones <h2>."""
    soup = _soup(html)
    people: list[dict] = []
    for h2 in soup.find_all("h2"):
        role = PEOPLE_SECTIONS.get(_text(h2).casefold())
        if role is None:
            continue
        box = h2.find_next_sibling("div")
        for p in box.find_all("p") if box else []:
            link = p.find("a", href=True)
            span = p.find("span")
            full_name = _text(link) if link else _text(p).replace(_text(span), "").strip()
            if not full_name:
                continue
            pid = None
            if link:
                m = re.search(r"/(\d+)/?$", link["href"])
                pid = m.group(1) if m else None
            people.append(
                {
                    "full_name": full_name,
                    "role": "director" if "responsable" in _text(span).casefold() else role,
                    "external_id": pid,
                    "position": None,
                    "profile_url": link["href"] if link else None,
                }
            )
    return people
