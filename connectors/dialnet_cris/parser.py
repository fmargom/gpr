"""Parser de portales Dialnet CRIS (funciones puras HTML -> dict). Ver docs/fuentes/dialnet-cris.md.

Páginas (idénticas en todas las universidades con Dialnet CRIS):
- /grupos/listado_todos_alfabetico: tarjetas `c-grupo-card` (acrónimo + nombre) de todos los grupos activos.
- /grupos/{id}/detalle: cabecera (acrónimo/nombre), responsables, departamento, web, descripción y miembros.
- /grupos/{id}/lineas: lista de líneas de investigación.
"""

from __future__ import annotations

import re
from urllib.parse import urljoin, urlsplit

from bs4 import BeautifulSoup

GROUP_HREF_RE = re.compile(r"^/grupos/(\d+)/detalle$")
LINES_HREF_RE = re.compile(r"^/grupos/\d+/lineas$")
PERSON_HREF_RE = re.compile(r"/investigadores/(\d+)/detalle")

# Etiqueta de rol en la tarjeta de miembro (es/en) -> rol del modelo. Sin etiqueta = miembro.
ROLES = {
    "responsable": "director",
    "leader": "director",
    "colaborador": "collaborator",
    "colaboradora": "collaborator",
    "contributor": "collaborator",
}
PARENT_LABELS = ("departamento", "department", "instituto", "institute", "unidad", "unit")
WEB_LABELS = ("página web", "web page", "website", "web")


def _soup(html: str) -> BeautifulSoup:
    return BeautifulSoup(html, "lxml")


def _text(node) -> str:
    return " ".join(node.get_text(" ", strip=True).split()) if node else ""


def parse_group_list(html: str) -> dict[str, dict]:
    """Listado alfabético: {id: {"acronym", "name"}} de los grupos activos."""
    soup = _soup(html)
    root = soup.find(id="grupos-activos") or soup
    out: dict[str, dict] = {}
    for card in root.select(".c-grupo-card__content"):
        a = card.find("a", href=True)
        m = GROUP_HREF_RE.match(a["href"].strip()) if a else None
        if m:
            out.setdefault(
                m.group(1),
                {
                    "acronym": _text(card.select_one(".c-grupo-card__acronimo")) or None,
                    "name": _text(card.select_one(".c-grupo-card__nombre")),
                },
            )
    return out


def _detail_fields(soup: BeautifulSoup) -> dict[str, list]:
    """Filas "Etiqueta: valor" de la ficha -> {etiqueta en minúsculas: [nodos <p>]}."""
    fields: dict[str, list] = {}
    for p in soup.select("p.grupo-detalles__detalle"):
        label = p.find("span")
        if label:
            fields.setdefault(_text(label).rstrip(":").casefold(), []).append(p)
    return fields


def _member(item, base_url: str) -> dict | None:
    card = item.select_one(".c-persona-card__detalles")
    if not card:
        return None
    parts = [_text(card.select_one(".c-persona-card__nombre")), _text(card.select_one(".c-persona-card__apellidos"))]
    full_name = " ".join(p for p in parts if p)
    if not full_name:
        return None
    a = card.find("a", href=True)
    pid = item.get("data-id")
    if not pid and a and (m := PERSON_HREF_RE.search(a["href"])):
        pid = m.group(1)
    label = _text(card.select_one(".c-persona-card__rol")).casefold()
    return {
        "full_name": full_name,
        "role": ROLES.get(label, "unknown") if label else "member",
        "external_id": pid or None,
        "position": None,
        "profile_url": urljoin(base_url, a["href"]) if a else None,
    }


def _area(soup: BeautifulSoup) -> str | None:
    """Área del grupo desde "Clasificaciones": Áreas AEI > Área de Aplicación > Área UNESCO."""
    found: dict[str, str] = {}
    for li in soup.select("ul.grupo-clasificaciones li"):
        spans = li.find_all("span", recursive=False)
        if len(spans) < 2:
            continue
        label = _text(spans[0]).rstrip(": ").casefold()
        values = [_text(s).rstrip(", ").strip() for s in spans[1:]]
        found.setdefault(label, ", ".join(v for v in values if v))
    for prefix in ("áreas aei", "área aei", "área de aplicación", "área unesco"):
        for label, value in found.items():
            if label.startswith(prefix) and value:
                return value
    return None


def parse_group_detail(html: str, base_url: str) -> dict:
    """Ficha /grupos/{id}/detalle -> nombre, acrónimo, departamento, web, descripción y miembros."""
    soup = _soup(html)
    head = soup.select_one(".grupo-nombre")
    h1, h2 = (_text(head.find("h1")), _text(head.find("h2"))) if head else ("", "")
    name, acronym = (h2, h1 or None) if h2 else (h1, None)

    fields = _detail_fields(soup)
    parent = next((_text(fields[k][0].find("a")) or None for k in PARENT_LABELS if k in fields), None)

    website = None
    portal_host = urlsplit(base_url).netloc
    for p in (p for k in WEB_LABELS for p in fields.get(k, [])):
        a = p.find("a", href=True)
        href = a["href"].strip() if a else ""
        # Muchos grupos ponen como "web" su propia ficha del portal: no aporta nada.
        if href.startswith("http") and urlsplit(href).netloc != portal_host:
            website = href
            break

    # Miembros: sección #miembros (rol en la tarjeta) + sección "Colaboradores/as" (todos colaboradores).
    # Se ignora la "Relación histórica de miembros" (#timeline-miembros-grupo), que incluye antiguos miembros.
    members = []
    for section in soup.select("section.grupo-miembros"):
        if section.get("id") == "timeline-miembros-grupo":
            continue
        collab = section.get("id") != "miembros" and "colaborador" in _text(section.find("h2")).casefold()
        for item in section.select(".grupo-miembros__item"):
            if m := _member(item, base_url):
                if collab:
                    m["role"] = "collaborator"
                members.append(m)
    return {
        "name": name,
        "acronym": acronym if acronym != name else None,
        "area": _area(soup),
        "parent_unit": parent,
        "website": website,
        "description": _text(soup.select_one("#grupo-detalles-descripcion")) or None,
        # La pestaña de líneas solo existe si el grupo tiene líneas (si no, /lineas da 404)
        "has_lines": bool(soup.find("a", href=LINES_HREF_RE)),
        "researchers": members,
    }


def parse_lines(html: str) -> list[str]:
    """Pestaña /grupos/{id}/lineas -> nombres de líneas (en orden, sin vacíos ni punto final)."""
    section = _soup(html).select_one("section.grupo-lineas")
    if not section:
        return []
    return [t for li in section.find_all("li") if (t := _text(li).rstrip(" ."))]
