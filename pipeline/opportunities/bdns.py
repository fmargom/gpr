"""Convocatorias de la BDNS / Sistema Nacional de Publicidad de Subvenciones para estudiantes e investigadores.

    uv run python -m pipeline.opportunities.bdns [--days 120] [--limit 30] [--database-url ...]

Usa la API pública de infosubvenciones.es (https://www.infosubvenciones.es/bdnstrans/api): búsqueda por texto
con términos de becas/contratos predoctorales/prácticas, filtro de relevancia por título y ficha de cada
convocatoria para el plazo. Las convocatorias de la propia AEI se dejan al conector `aei` (fuente primaria).
"""

from __future__ import annotations

import argparse
import re
import time
from datetime import date, timedelta

import httpx

from .load import upsert, write_jsonl
from .model import OpportunityRecord, classify, compute_status, is_relevant, norm

SOURCE = "bdns"
API = "https://www.infosubvenciones.es/bdnstrans/api"
PUBLIC_URL = "https://www.infosubvenciones.es/bdnstrans/GE/es/convocatorias/{code}"
USER_AGENT = "gpr-pipeline (orientador de investigacion universitaria; SCRUM-107)"
QUERIES = ("predoctoral", "posdoctoral", "doctorado", "becas", "prácticas", "investigador", "trabajo fin de")
AEI_ORGAN = "agencia estatal de investigacion"
# Contexto universitario/investigador exigido en el título o en el órgano convocante (descarta becas municipales
# de transporte, deporte, etc.).
ACADEMIC = re.compile(r"universi|investigaci|cientific|ciencia|doctor|\btfg\b|\btfm\b|trabajo fin de|\bgrado\b|master")


def organization(item: dict) -> str | None:
    """El órgano más concreto: nivel3 si existe; si no, nivel2 (p. ej. la universidad)."""
    org = item.get("organo") or item
    return (org.get("nivel3") or org.get("nivel2") or "").strip().title() or None


def location(item: dict) -> str | None:
    regions = [r.get("descripcion", "") for r in item.get("regiones") or []]
    if regions:
        return regions[0].split(" - ", 1)[-1].title()
    org = item.get("organo") or item
    return "España" if org.get("nivel1") == "ESTADO" else None


def keep(item: dict) -> bool:
    title, org = item.get("descripcion") or "", norm(organization(item))
    return is_relevant(title) and AEI_ORGAN not in org and bool(ACADEMIC.search(f"{norm(title)} {org}"))


def to_record(detail: dict, today: date | None = None) -> OpportunityRecord:
    code = str(detail.get("codigoBDNS") or detail.get("numeroConvocatoria"))
    title = (detail.get("descripcion") or "").strip()
    start = date.fromisoformat(detail["fechaInicioSolicitud"]) if detail.get("fechaInicioSolicitud") else None
    deadline = date.fromisoformat(detail["fechaFinSolicitud"]) if detail.get("fechaFinSolicitud") else None
    fallback = "open" if detail.get("abierto") else None
    if fallback is None and not deadline and detail.get("fechaRecepcion"):
        # Sin plazo publicado: se considera abierta durante 60 días desde su registro.
        received = date.fromisoformat(detail["fechaRecepcion"])
        fallback = "open" if (today or date.today()) - received <= timedelta(days=60) else "closed"
    beneficiaries = ", ".join(b["descripcion"].strip() for b in detail.get("tiposBeneficiarios") or [])
    typ, level = classify(title)
    url = PUBLIC_URL.format(code=code)
    return OpportunityRecord(
        title=title[:500],
        url=url,
        source=SOURCE,
        source_url=f"{API}/convocatorias?numConv={code}&vpd=GE",
        type=typ,
        level=level,
        organization=organization(detail),
        description=(detail.get("descripcionBasesReguladoras") or detail.get("descripcionFinalidad") or None),
        eligibility=f"Beneficiarios: {beneficiaries}" if beneficiaries else None,
        location=location(detail),
        deadline=deadline,
        status=compute_status(start, deadline, today, fallback=fallback),
    )


class Bdns:
    def __init__(self, client: httpx.Client | None = None, delay: float = 0.5):
        self.client = client or httpx.Client(timeout=30, headers={"User-Agent": USER_AGENT})
        self.delay = delay

    def get(self, path: str, **params) -> dict:
        time.sleep(self.delay)
        return self.client.get(f"{API}{path}", params={"vpd": "GE", **params}).raise_for_status().json()

    def search(self, text: str, since: date, page_size: int = 50, max_pages: int = 4) -> list[dict]:
        found = []
        for page in range(max_pages):
            data = self.get(
                "/convocatorias/busqueda",
                descripcion=text,
                page=page,
                pageSize=page_size,
                order="fechaRecepcion",
                direccion="desc",
            )
            items = data.get("content") or []
            recent = [i for i in items if date.fromisoformat(i["fechaRecepcion"]) >= since]
            found += recent
            if len(recent) < len(items) or data.get("last", True):
                break
        return found

    def detail(self, code: str) -> dict:
        return self.get("/convocatorias", numConv=code)


def fetch(
    days: int = 120, limit: int | None = None, bdns: Bdns | None = None, today: date | None = None
) -> list[OpportunityRecord]:
    bdns = bdns or Bdns()
    since = (today or date.today()) - timedelta(days=days)
    candidates: dict[str, dict] = {}
    for q in QUERIES:
        for item in bdns.search(q, since):
            if keep(item):
                candidates.setdefault(item["numeroConvocatoria"], item)
    records = []
    for code in sorted(candidates, key=lambda c: candidates[c]["fechaRecepcion"], reverse=True):
        records.append(to_record(bdns.detail(code), today))
        if limit and len(records) >= limit:
            break
    return records


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--days", type=int, default=120, help="convocatorias registradas en los últimos N días")
    ap.add_argument("--limit", type=int, default=None)
    ap.add_argument("--database-url", help="si se da, hace el upsert (explícito: nunca se toma de DATABASE_URL)")
    args = ap.parse_args()
    records = fetch(args.days, args.limit)
    print(f"{len(records)} oportunidades BDNS -> {write_jsonl(records, SOURCE)}")
    for r in records:
        print(
            f"  [{r.status:8}] {r.type:11} {str(r.deadline or '-'):10} {(r.organization or '')[:30]:30} {r.title[:70]}"
        )
    if args.database_url:
        print(f"upsert: {upsert(args.database_url, records)} filas")


if __name__ == "__main__":
    main()
