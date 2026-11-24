"""Banco de imágenes con licencia libre (Wikimedia Commons) para universidades y áreas temáticas.

Uso:  uv run --group images python -m pipeline.images [--only universities|areas]

Para cada universidad de ``data/universities.csv`` busca una foto de campus/edificio y su logo o
escudo; para cada área temática, una foto representativa. Solo acepta licencias CC0, dominio
público, CC-BY y CC-BY-SA, y guarda autor, licencia y página de origen para el crédito.

Salidas:
- ``data/images/universities.json`` y ``data/images/areas.json`` (metadatos y crédito), copiados
  también en ``frontend/src/data/images/``.
- ``frontend/public/img/universities/<code>-{hero,thumb}.webp`` y ``<code>-logo.(svg|png)``.
- ``frontend/public/img/areas/<slug>.webp``.
"""

from __future__ import annotations

import argparse
import csv
import html
import io
import json
import re
import time
from pathlib import Path

import httpx

ROOT = Path(__file__).resolve().parent.parent
DATA_DIR = ROOT / "data" / "images"
PUBLIC_DIR = ROOT / "frontend" / "public" / "img"
# Copia para el frontend: Vercel compila solo frontend/, así que no puede leer data/ del repo.
FRONTEND_DATA_DIR = ROOT / "frontend" / "src" / "data" / "images"
API = "https://commons.wikimedia.org/w/api.php"
USER_AGENT = "GPR-image-bank/0.1 (academic project; https://github.com/cofrian/gpr) python-httpx"

HERO_WIDTH = 1600
THUMB_WIDTH = 600
AREA_WIDTH = 1200

# Consultas por universidad: primero las más específicas. Se puede fijar un fichero con "File:...".
UNIVERSITY_QUERIES: dict[str, dict[str, list[str]]] = {
    "UPV": {
        "photo": ["Universitat Politècnica de València campus", "Universidad Politécnica de Valencia"],
        # Marca oficial; en la web se usa solo el sello recortado (las otras eran de un vicerrectorado y de un partido).
        "logo": ["File:LOGOUPV.png"],
    },
    "UV": {
        "photo": [
            "Universitat de València La Nau",
            "Universitat de València campus Burjassot",
            "Universitat de València",
        ],
        "logo": ["Logo Universitat de València", "Escut Universitat de València"],
    },
    "UC3M": {
        "photo": [
            "Universidad Carlos III de Madrid Getafe",
            "Universidad Carlos III Leganés",
            "Universidad Carlos III",
        ],
        "logo": ["Logo Universidad Carlos III de Madrid", "UC3M logo"],
    },
    "UA": {
        "photo": ["Universidad de Alicante campus", "Universidad de Alicante San Vicente del Raspeig"],
        "logo": ["File:Logo Universidad de Alicante.jpg", "Logo Universidad de Alicante"],
    },
    "UPM": {
        "photo": [
            "Universidad Politécnica de Madrid rectorado",
            "ETSI Industriales Madrid",
            "Universidad Politécnica de Madrid",
        ],
        "logo": ["Logo Universidad Politécnica de Madrid", "Escudo Universidad Politécnica de Madrid"],
    },
    # Logos fijados a mano: la búsqueda libre devolvía logos de otras entidades (UNIR, tuna, seminarios).
    "UGR": {"photo": ["Universidad de Granada"], "logo": ["File:GranadaUniversitas31.png"]},
    "ULE": {"photo": ["Universidad de León"], "logo": ["File:Escudo de la Universidad de León.svg"]},
    # UNIRIOJA y UBU no tienen logo con licencia libre en Commons ("Universidad_de_Burgos_logo.jpg"
    # es la foto de una escultura): van sin logo.
    "UNIRIOJA": {"photo": ["Universidad de La Rioja"], "logo": []},
    "UBU": {"photo": ["Universidad de Burgos"], "logo": []},
}

AREAS: list[dict[str, object]] = [
    {
        "slug": "ia-computacion",
        "label": "Inteligencia artificial y computación",
        "queries": ["data center servers", "supercomputer MareNostrum", "computer cluster"],
    },
    {"slug": "energia", "label": "Energía", "queries": ["solar power plant photovoltaic", "wind turbines wind farm"]},
    {
        "slug": "salud-biomedicina",
        "label": "Salud y biomedicina",
        "queries": ["laboratory pipette biology research", "microscope laboratory research"],
    },
    {"slug": "aeroespacial", "label": "Aeroespacial", "queries": ["Ariane 5 launch", "International Space Station"]},
    {
        "slug": "agroalimentacion",
        "label": "Agroalimentación",
        "queries": ["wheat field agriculture", "orange orchard Valencia"],
    },
    {
        "slug": "medio-ambiente-clima",
        "label": "Medio ambiente y clima",
        "queries": ["Albufera de València", "forest landscape Spain"],
    },
    {
        "slug": "ingenieria",
        "label": "Ingeniería",
        "queries": ["industrial robot arm", "bridge construction engineering"],
    },
    {
        "slug": "ciencias-sociales-derecho",
        "label": "Ciencias sociales y derecho",
        "queries": ["library reading room", "Congreso de los Diputados hemiciclo"],
    },
    {
        "slug": "humanidades",
        "label": "Humanidades",
        "queries": ["old library books manuscripts", "Biblioteca Histórica Universitat de València"],
    },
    {
        "slug": "fisica-materiales",
        "label": "Física y materiales",
        "queries": ["laser optics laboratory", "particle accelerator CERN"],
    },
    {
        "slug": "telecomunicaciones",
        "label": "Telecomunicaciones",
        "queries": ["optical fiber cable", "telecommunication antenna tower"],
    },
    {"slug": "matematicas", "label": "Matemáticas", "queries": ["Mandelbrot set", "mathematics blackboard equations"]},
]

FREE_LICENSE = re.compile(r"^(cc0|public domain|pd|cc by(-sa)? [0-9.]+( [a-z]+)?|cc by(-sa)?)$", re.I)


def clean(text: str | None) -> str:
    """Quita etiquetas HTML de los metadatos de Commons."""
    if not text:
        return ""
    return re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", "", text))).strip()


def is_free(license_short: str) -> bool:
    return bool(FREE_LICENSE.match(license_short.strip()))


def search(client: httpx.Client, query: str, *, width: int, limit: int = 15) -> list[dict]:
    """Busca ficheros en Commons y devuelve candidatos con imageinfo y extmetadata."""
    params = {
        "action": "query",
        "format": "json",
        "generator": "search",
        "gsrnamespace": 6,
        "gsrsearch": query,
        "gsrlimit": limit,
        "prop": "imageinfo",
        "iiprop": "url|size|mime|extmetadata",
        "iiurlwidth": width,
    }
    if query.startswith("File:"):  # fichero fijado a mano
        del params["generator"], params["gsrnamespace"], params["gsrsearch"], params["gsrlimit"]
        params["titles"] = query
    resp = client.get(API, params=params)
    resp.raise_for_status()
    pages = resp.json().get("query", {}).get("pages", {})
    return sorted(pages.values(), key=lambda p: p.get("index", 0))


def to_record(page: dict) -> dict | None:
    info = (page.get("imageinfo") or [None])[0]
    if not info:
        return None
    meta = info.get("extmetadata", {})
    license_short = clean(meta.get("LicenseShortName", {}).get("value"))
    if not is_free(license_short):
        return None
    return {
        "title": page["title"],
        "image_url": info["url"],
        "thumb_url": info.get("thumburl", info["url"]),
        "mime": info.get("mime", ""),
        "width": info.get("width", 0),
        "height": info.get("height", 0),
        "author": clean(meta.get("Artist", {}).get("value")) or "Desconocido",
        "license": license_short,
        "license_url": clean(meta.get("LicenseUrl", {}).get("value")),
        "source_page": info.get("descriptionurl", ""),
    }


def pick_photo(client: httpx.Client, queries: list[str], width: int) -> dict | None:
    for q in queries:
        for page in search(client, q, width=width):
            rec = to_record(page)
            if not rec or rec["mime"] not in ("image/jpeg", "image/png", "image/webp"):
                continue
            if rec["width"] < 1000 or rec["width"] < rec["height"]:  # apaisadas y con resolución
                continue
            if re.search(r"logo|escudo|escut|map|mapa|plano|seal|dall-e|ai-generated|midjourney", rec["title"], re.I):
                continue
            return rec
        time.sleep(0.5)
    return None


def pick_logo(client: httpx.Client, queries: list[str]) -> dict | None:
    for q in queries:
        for page in search(client, q, width=600):
            rec = to_record(page)
            if not rec or rec["mime"] not in ("image/svg+xml", "image/png", "image/jpeg"):
                continue
            if not q.startswith("File:") and not re.search(r"logo|escudo|escut|marca|seal|coat", rec["title"], re.I):
                continue
            return rec
        time.sleep(0.5)
    return None


def download(client: httpx.Client, url: str) -> bytes:
    for attempt in range(4):
        resp = client.get(url)
        if resp.status_code == 429:
            time.sleep(5 * (attempt + 1))
            continue
        resp.raise_for_status()
        return resp.content
    resp.raise_for_status()
    return resp.content


def save_webp(data: bytes, dest: Path, width: int, quality: int = 72) -> None:
    from PIL import Image  # dependencia del grupo "images"

    img = Image.open(io.BytesIO(data)).convert("RGB")
    if img.width > width:
        img = img.resize((width, round(img.height * width / img.width)), Image.LANCZOS)
    dest.parent.mkdir(parents=True, exist_ok=True)
    img.save(dest, "WEBP", quality=quality, method=6)


def save_png(data: bytes, dest: Path) -> None:
    from PIL import Image

    Image.open(io.BytesIO(data)).save(dest, "PNG", optimize=True)


def credit(rec: dict, **extra: object) -> dict:
    keys = ("image_url", "thumb_url", "author", "license", "license_url", "source_page")
    return {**extra, **{k: rec[k] for k in keys}}


def run_universities(client: httpx.Client) -> list[dict]:
    with (ROOT / "data" / "universities.csv").open(encoding="utf-8") as fh:
        unis = list(csv.DictReader(fh))
    out_dir = PUBLIC_DIR / "universities"
    results = []
    for uni in unis:
        code = uni["code"]
        queries = UNIVERSITY_QUERIES.get(code, {"photo": [uni["name"]], "logo": [f"Logo {uni['name']}"]})
        entry: dict[str, object] = {"code": code, "name": uni["name"]}
        photo = pick_photo(client, queries["photo"], HERO_WIDTH)
        if photo:
            data = download(client, photo["thumb_url"])
            save_webp(data, out_dir / f"{code.lower()}-hero.webp", HERO_WIDTH)
            save_webp(data, out_dir / f"{code.lower()}-thumb.webp", THUMB_WIDTH)
            entry.update(credit(photo), hero=f"/img/universities/{code.lower()}-hero.webp")
            entry["thumb"] = f"/img/universities/{code.lower()}-thumb.webp"
        logo = pick_logo(client, queries["logo"])
        if logo:
            ext = "svg" if logo["mime"] == "image/svg+xml" else "png"
            dest = out_dir / f"{code.lower()}-logo.{ext}"
            if ext == "svg":
                dest.write_bytes(download(client, logo["image_url"]))
            else:
                save_png(download(client, logo["thumb_url"]), dest)
            entry["logo"] = {"src": f"/img/universities/{dest.name}", **credit(logo)}
        print(f"{code}: foto={'sí' if photo else 'NO'} logo={'sí' if logo else 'NO'}")
        results.append(entry)
    return results


def run_areas(client: httpx.Client) -> list[dict]:
    results = []
    for area in AREAS:
        rec = pick_photo(client, list(area["queries"]), AREA_WIDTH)  # type: ignore[arg-type]
        if not rec:
            print(f"{area['slug']}: NO")
            continue
        save_webp(download(client, rec["thumb_url"]), PUBLIC_DIR / "areas" / f"{area['slug']}.webp", AREA_WIDTH)
        results.append(credit(rec, slug=area["slug"], label=area["label"], src=f"/img/areas/{area['slug']}.webp"))
        print(f"{area['slug']}: {rec['title']}")
    return results


def write_json(name: str, data: list[dict]) -> None:
    text = json.dumps(data, ensure_ascii=False, indent=2) + "\n"
    for base in (DATA_DIR, FRONTEND_DATA_DIR):
        base.mkdir(parents=True, exist_ok=True)
        (base / name).write_text(text, encoding="utf-8")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--only", choices=["universities", "areas"])
    args = parser.parse_args()
    with httpx.Client(headers={"User-Agent": USER_AGENT}, timeout=60, follow_redirects=True) as client:
        if args.only in (None, "universities"):
            write_json("universities.json", run_universities(client))
        if args.only in (None, "areas"):
            write_json("areas.json", run_areas(client))


if __name__ == "__main__":
    main()
