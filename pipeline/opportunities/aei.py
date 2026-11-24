"""Convocatorias de la Agencia Estatal de Investigación (aei.gob.es) para estudiantes e investigadores (SCRUM-107).

    uv run python -m pipeline.opportunities.aei [--pages 3] [--limit 20] [--database-url ...]

Recorre el buscador público de convocatorias (/convocatorias/buscador-convocatorias?page=N, permitido por
robots.txt), se queda con las de recursos humanos (FPI, FPU, Juan de la Cierva, Ramón y Cajal, Torres Quevedo,
doctorados industriales...) y lee la ficha de cada una para el plazo y la descripción.
"""

from __future__ import annotations

import argparse
import re
import time
from datetime import date

import httpx
from bs4 import BeautifulSoup

from .load import upsert, write_jsonl
from .model import OpportunityRecord, classify, compute_status, is_relevant

SOURCE = "aei"
BASE = "https://www.aei.gob.es"
LISTING = f"{BASE}/convocatorias/buscador-convocatorias"
ORGANIZATION = "Agencia Estatal de Investigación"
USER_AGENT = "gpr-pipeline (orientador de investigacion universitaria; SCRUM-107)"


def parse_listing(html: str) -> list[tuple[str, str, str | None]]:
    """[(url, título, estado publicado 'open'/'closed')] de una página del buscador."""
    soup = BeautifulSoup(html, "lxml")
    items = []
    for li in soup.select(".views-field-title"):
        a = li.find("a", href=True)
        if not a or "/buscador-convocatorias/" not in a["href"]:
            continue
        status_el = li.find_next_sibling(class_="views-field-field-status")
        state = status_el.get_text(" ", strip=True).lower() if status_el else ""
        status = "open" if "abierta" in state else "closed" if "cerrada" in state else None
        items.append(
            (BASE + a["href"] if a["href"].startswith("/") else a["href"], a.get_text(" ", strip=True), status)
        )
    return items


def has_next(html: str) -> bool:
    return "pager__item--next" in html


def parse_detail(html: str) -> dict:
    """Plazo (inicio más temprano, fin más tardío), descripción y subprograma de la ficha."""
    soup = BeautifulSoup(html, "lxml")
    dates = sorted(
        date.fromisoformat(t["datetime"][:10])
        for t in soup.select(".field--name-field-application-dates time[datetime]")
    )
    body = soup.select_one(".field--name-body")
    description = re.sub(r"\s+", " ", body.get_text(" ", strip=True)) if body else None
    sub = soup.select_one(".field--name-field-subprogram")
    title = soup.select_one("h1")
    return {
        "start": dates[0] if dates else None,
        "deadline": dates[-1] if len(dates) > 1 else None,
        "description": description[:2000] if description else None,
        "subprogram": sub.get_text(" ", strip=True) if sub else None,
        "title": title.get_text(" ", strip=True) if title else None,
    }


def to_record(
    url: str, title: str, listed_status: str | None, detail: dict, today: date | None = None
) -> OpportunityRecord:
    typ, level = classify(title)
    return OpportunityRecord(
        title=title,
        url=url,
        source=SOURCE,
        source_url=url,
        type=typ,
        level=level,
        organization=ORGANIZATION,
        description=detail.get("description"),
        eligibility=detail.get("subprogram"),
        location="España",
        deadline=detail.get("deadline"),
        status=compute_status(detail.get("start"), detail.get("deadline"), today, fallback=listed_status),
    )


def fetch(
    pages: int = 3, limit: int | None = None, delay: float = 1.0, client: httpx.Client | None = None
) -> list[OpportunityRecord]:
    client = client or httpx.Client(timeout=30, headers={"User-Agent": USER_AGENT}, follow_redirects=True)
    records: list[OpportunityRecord] = []
    for page in range(pages):
        html = client.get(LISTING, params={"page": page} if page else None).raise_for_status().text
        for url, title, status in parse_listing(html):
            if not is_relevant(title):
                continue
            time.sleep(delay)
            detail = parse_detail(client.get(url).raise_for_status().text)
            records.append(to_record(url, title, status, detail))
            if limit and len(records) >= limit:
                return records
        if not has_next(html):
            break
        time.sleep(delay)
    return records


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--pages", type=int, default=3, help="páginas del buscador (10 convocatorias cada una)")
    ap.add_argument("--limit", type=int, default=None)
    ap.add_argument("--database-url", help="si se da, hace el upsert (explícito: nunca se toma de DATABASE_URL)")
    args = ap.parse_args()
    records = fetch(args.pages, args.limit)
    print(f"{len(records)} oportunidades AEI -> {write_jsonl(records, SOURCE)}")
    for r in records:
        print(f"  [{r.status:8}] {r.type:11} {str(r.deadline or '-'):10} {r.title[:90]}")
    if args.database_url:
        print(f"upsert: {upsert(args.database_url, records)} filas")


if __name__ == "__main__":
    main()
