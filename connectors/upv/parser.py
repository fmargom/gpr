"""Parser de Explora I+D+i UPV (funciones puras HTML -> dict). Ver docs/fuentes/upv-explora.md."""

from __future__ import annotations

import re

from bs4 import BeautifulSoup


def _soup(html: str) -> BeautifulSoup:
    return BeautifulSoup(html, "lxml")


def _text(node) -> str:
    return " ".join(node.get_text(" ", strip=True).split()) if node else ""


def parse_structure_codes(html: str) -> list[dict]:
    """Listado `tipo=linea_investigacion`: códigos de estructura del facet `tipoEst`.

    Devuelve [{"code": "IIAMA", "name": "...", "n_lines": 77}, ...] en el orden del portal.
    """
    soup = _soup(html)
    out = []
    for inp in soup.select('input[name="tipoEst"][type="checkbox"]'):
        label = soup.find("label", attrs={"for": inp.get("id")})
        label_text = _text(label)
        m = re.match(r"^(.*?)\s*\((\d+)\)\s*$", label_text)
        name, n = (m.group(1), int(m.group(2))) if m else (label_text, None)
        out.append({"code": inp["value"].strip(), "name": name, "n_lines": n})
    return out


def parse_lines_page(html: str) -> dict:
    """Ficha `ficha-investigacion/linea_investigacion/{COD}`: nombre, web, cifras y líneas."""
    soup = _soup(html)
    name = _text(soup.select_one(".imc--detall-titol h1"))
    web = soup.select_one(".imc--detall-titol .more-url a[href]")

    n_researchers = None
    for li in soup.select(".imc--cifres li"):
        if _text(li.find("strong")).lower() == "investigadores":
            digits = re.sub(r"\D", "", _text(li.find("span")))
            n_researchers = int(digits) if digits else None

    lines = []
    for li in soup.select(".imc--llistat li"):
        category = _text(li.find("b")) or None
        desc_node = li.select_one(".descripcionLinea")
        description = _text(desc_node) or None
        # El título es el texto entre </b>. y <br/>: se reconstruye quitando categoría y descripción.
        if desc_node:
            desc_node.extract()
        if li.find("b"):
            li.find("b").extract()
        title = _text(li).lstrip(". ").strip()
        title = re.sub(r"\.$", "", title).strip()
        if description:
            description = re.sub(r"\.\.$", ".", description).strip()
        if title:
            lines.append({"name": title, "category": category, "description": description})

    return {
        "name": name,
        "website": web["href"].strip() if web else None,
        "n_researchers": n_researchers,
        "lines": lines,
    }


# --- Capacidades (SCRUM-128) -----------------------------------------------------------------------------------
# La ficha de estructura (`ficha-estructura/estructura/{COD}`) tiene un acordeón con la oferta de la estructura.
# Sección del acordeón -> `kind` del modelo. "Proyectos" no es una capacidad y se ignora.
CAPABILITY_SECTIONS = {
    "servicios de i+d": "service",
    "patentes": "technology",
    "software": "technology",
}
EXPLORA = "https://aplicat.upv.es"
_PATENT_CODE = re.compile(r"^[A-Z]{1,3}-?\d+-\d{4}\s+-\s+")


def parse_capabilities(html: str) -> list[dict]:
    """Ficha de estructura: [{"name", "kind", "url"}] de "Servicios de I+D", "Patentes" y "Software"."""
    soup = _soup(html)
    out: list[dict] = []
    for header in soup.select(".ui-accordion-header"):
        kind = CAPABILITY_SECTIONS.get(_text(header).casefold())
        panel = header.find_next_sibling("div")
        if kind is None or panel is None:
            continue
        for a in panel.select("a[href]"):
            name = _text(a)
            if not name:
                continue
            href = a["href"].strip()
            name = _PATENT_CODE.sub("", name)  # "K9103-2006 - Dispositivo..." -> "Dispositivo..."
            out.append({"name": name, "kind": kind, "url": EXPLORA + href if href.startswith("/") else href})
    return out


def parse_service_page(html: str) -> str | None:
    """Ficha `ficha-servicio/capacidad/{ID}`: texto libre que describe el servicio."""
    return _text(_soup(html).select_one(".imc--text-lliure")) or None


# --- Investigadores (SCRUM-138) ---------------------------------------------------------------------------------
# Explora no tiene fichas de persona ni listado de investigadores: la ficha de estructura solo da el recuento.
# Las únicas personas con nombre son los "Responsable científico" de las fichas de proyecto
# (`ficha-proyecto/proyecto/{ID}`, ID = año + secuencia), enlazadas desde la ficha de estructura.
_PROJECT_HREF = re.compile(r"/exploraupv/ficha-proyecto/proyecto/(\d+)$")


def parse_project_ids(html: str) -> list[str]:
    """Ficha de estructura: IDs de sus proyectos, del más reciente al más antiguo y sin duplicados."""
    ids = {m.group(1) for a in _soup(html).select("a[href]") if (m := _PROJECT_HREF.search(a["href"].strip()))}
    return sorted(ids, key=lambda i: (len(i), i), reverse=True)


def parse_project_responsibles(html: str) -> list[str]:
    """Ficha de proyecto: responsables científicos ("Apellidos Nombre", tal como los da el portal)."""
    names = [_text(s) for s in _soup(html).select('[itemprop="accountablePerson"]')]
    return [n for n in names if n]
