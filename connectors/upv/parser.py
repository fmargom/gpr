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
