"""Parser del HUB Digital de Innovación de la UPM (funciones puras). Ver docs/fuentes/upm.md.

La fuente es la API REST pública de WordPress del HUB (`/recursosidi/wp-json/wp/v2/donde`):
cada término de la taxonomía `donde` es un grupo, centro o instituto de I+D+i.
"""

from __future__ import annotations

import json
import re

from bs4 import BeautifulSoup

API = "https://www.upm.es/recursosidi/wp-json/wp/v2/donde"
# Sin `areas`/`palabras_clave`: vienen con objetos WP completos (~130 KB por término).
FIELDS = "id,name,slug,link,lang,id_grupo_portal,acronimo,resumen,descripcion,responsable,lineas,pagina_web"
PER_PAGE = 100


def page_url(page: int) -> str:
    return f"{API}?per_page={PER_PAGE}&lang=es&page={page}&_fields={FIELDS}"


def _clean(v) -> str:
    return " ".join(v.split()) if isinstance(v, str) else ""


def _html_text(html) -> str | None:
    if not isinstance(html, str) or not html.strip():
        return None
    soup = BeautifulSoup(html, "lxml")
    paras = [" ".join(p.get_text(" ", strip=True).split()) for p in soup.find_all("p")]
    text = "\n".join(p for p in paras if p) or " ".join(soup.get_text(" ", strip=True).split())
    return text or None


def group_type(name: str) -> str:
    n = name.casefold()
    if n.startswith("instituto"):
        return "institute"
    if n.startswith("centro"):
        return "centre"
    return "group"


def _website(v) -> str | None:
    v = _clean(v)
    if not v:
        return None
    if not re.match(r"^https?://", v, re.I):
        v = "http://" + v
    return v if re.match(r"^https?://[^\s/]+\.\S+", v, re.I) else None


def parse_terms_page(text: str) -> list[dict]:
    """Página JSON de la API -> lista de dicts normalizados (solo términos en español).

    `email` y `telefono` se ignoran a propósito (decisión D-13: sin datos de contacto).
    """
    out: list[dict] = []
    for t in json.loads(text):
        if t.get("lang", "es") != "es":
            continue
        name = _clean(t.get("name"))
        # El término "UPM" (id_grupo_portal "000") es una plantilla con valores de relleno.
        if not name or _clean(t.get("id_grupo_portal")) == "000":
            continue
        lines = [_clean(x) for x in str(t.get("lineas") or "").splitlines()]
        heads = [_clean(x) for x in str(t.get("responsable") or "").splitlines()]
        out.append(
            {
                "id": str(t["id"]),
                "portal_id": _clean(t.get("id_grupo_portal")) or None,
                "name": name,
                "acronym": _clean(t.get("acronimo")) or None,
                "group_type": group_type(name),
                "description": _html_text(t.get("descripcion")) or _html_text(t.get("resumen")),
                "website": _website(t.get("pagina_web")),
                "url": t.get("link"),
                "lines": [x for x in lines if x],
                "people": [{"full_name": h, "role": "director"} for h in heads if h],
            }
        )
    return out
