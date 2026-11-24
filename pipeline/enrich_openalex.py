"""Publicaciones desde OpenAlex (SCRUM-104).

    uv run python -m pipeline.enrich_openalex [--date 2026-11-07] [--universities UC3M] [--limit 20] [--dry-run]

Sigue el contrato de datos (docs/desarrollo/contrato-datos.md, regla 8):
modelo Pydantic -> CSV versionado en data/dataset/<fecha>/publications*.csv -> upsert en pipeline.load_publications.

1. Lee researchers.csv / memberships.csv del dataset y la ROR de cada universidad (data/universities.csv).
2. Casa cada investigador con un autor de OpenAlex:
   - ORCID, si el dataset lo trae (columna opcional `orcid`): casamiento directo.
   - Si no: búsqueda por nombre filtrada por la ROR de su universidad y comprobación local conservadora
     (nombre de pila completo + primer apellido; si hay dos o más candidatos compatibles, NO se casa).
3. Trae los trabajos de los últimos 5 años de cada autor casado y los agrega por grupo.

API pública sin clave (polite pool): `OPENALEX_MAILTO` (opcional) se envía como `mailto`; `OPENALEX_API_KEY`
(opcional) como `api_key`. Nunca se escribe un email en el código.

Ficheros que escribe (en la carpeta del dataset):
  publications.csv               una fila por trabajo (clave natural: openalex_id)
  publications_researchers.csv   autoría investigador <-> trabajo
  publications_groups.csv        grupo <-> trabajo (vía pertenencias)
  publications_authors.csv       casamientos investigador <-> autor OpenAlex (trazabilidad)
  publications_group_stats.csv   agregados por grupo: n.º trabajos y último año activo
  publications_manifest.json     recuentos, tasa de casamiento, checksums
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
import os
import re
import sqlite3
import time
import unicodedata
from collections import defaultdict
from collections.abc import Callable, Iterable
from datetime import UTC, date, datetime
from pathlib import Path

import httpx
from pydantic import BaseModel, ConfigDict

ROOT = Path(__file__).resolve().parents[1]
DATASETS = ROOT / "data" / "dataset"
API = "https://api.openalex.org"
YEARS_BACK = 5
MAX_FAILURES = 3  # fallos seguidos de OpenAlex antes de parar y escribir lo obtenido
PARTICLES = {"de", "del", "la", "las", "los", "y", "i", "da", "dos", "van", "von", "der", "d", "l"}
WORK_FIELDS = "id,doi,display_name,publication_year,type,cited_by_count,topics,primary_location,authorships"


# --------------------------------------------------------------------------------------------------------------
# Modelos (contrato)
# --------------------------------------------------------------------------------------------------------------
class _Strict(BaseModel):
    model_config = ConfigDict(extra="forbid")


class PublicationRecord(_Strict):
    openalex_id: str  # 'W2741809807'
    doi: str | None = None  # minúsculas, sin https://doi.org/
    title: str
    year: int | None = None
    venue: str | None = None
    pub_type: str | None = None
    cited_by_count: int = 0
    topics: str | None = None  # temas OpenAlex separados por '; '
    url: str | None = None
    source_url: str
    retrieved_at: datetime


class AuthorMatch(_Strict):
    university_code: str
    researcher_key: str
    openalex_author_id: str
    method: str  # 'orcid' | 'name+ror'
    display_name: str
    works_count: int = 0


class ResearcherPublication(_Strict):
    university_code: str
    researcher_key: str
    openalex_id: str
    author_position: int | None = None
    source_url: str
    retrieved_at: datetime


class GroupPublication(_Strict):
    university_code: str
    group_external_id: str
    openalex_id: str
    source_url: str
    retrieved_at: datetime


COLUMNS = {
    "publications": list(PublicationRecord.model_fields),
    "publications_researchers": list(ResearcherPublication.model_fields),
    "publications_groups": list(GroupPublication.model_fields),
    "publications_authors": list(AuthorMatch.model_fields),
    "publications_group_stats": ["university_code", "group_external_id", "n_works", "last_year"],
}


# --------------------------------------------------------------------------------------------------------------
# Nombres
# --------------------------------------------------------------------------------------------------------------
def _norm(s: str) -> str:
    s = unicodedata.normalize("NFKD", s.casefold())
    s = "".join(c for c in s if not unicodedata.combining(c))
    s = re.sub(r"[^a-z, ]", " ", s.replace("-", " "))
    return " ".join(s.split())


ABBREV = {"ma": "maria", "mª": "maria", "fco": "francisco", "jm": "jose maria"}


def split_name(normalized_name: str) -> tuple[list[str], list[str]] | None:
    """'bergel sainz de baranda, yolanda' -> (apellidos, nombre) sin partículas.

    Sin coma (p. ej. la UGR publica 'Nombre Apellidos', SCRUM-147) se toma el primer token como nombre de pila
    y el resto como apellidos: 'angel gil hernandez' -> (['gil', 'hernandez'], ['angel']). Así se exige
    nombre + primer token siguiente en vez de TODOS los tokens (que casi nunca aparecen en OpenAlex).
    None si no se puede separar.
    """
    if "," not in normalized_name:
        toks = [w for t in normalized_name.split() for w in ABBREV.get(t, t).split()]
        toks = [t for t in toks if t not in PARTICLES]
        rest = [t for t in toks[1:] if len(t) > 1]
        return (rest, toks[:1]) if toks and len(toks[0]) > 1 and rest else None
    surn, given = normalized_name.split(",", 1)
    given = " ".join(ABBREV.get(t, t) for t in given.split())
    s = [t for t in surn.split() if t not in PARTICLES]
    g = [t for t in given.split() if t not in PARTICLES]
    return (s, g) if s and g else None


def _compatible_one(parts: tuple[list[str], list[str]] | None, raw_tokens: list[str], cand: str) -> bool:
    tokens = [t for t in _norm(cand).replace(",", " ").split() if t not in PARTICLES]
    own = set(raw_tokens)
    # 1) Ningún token del candidato puede ser ajeno al investigador (iniciales: deben casar con algún token).
    for t in tokens:
        if len(t) == 1:
            if not any(o.startswith(t) for o in own):
                return False
        elif t not in own:
            return False
    full = set(t for t in tokens if len(t) > 1)
    if parts is None:
        return len(raw_tokens) >= 2 and all(t in full for t in raw_tokens)
    surn, given = parts
    # 2) Nombre de pila completo y primer apellido presentes.
    return given[0] in full and surn[0] in full


def name_compatible(normalized_name: str, candidate_names: Iterable[str]) -> bool:
    """Conservador: algún nombre/alias del candidato contiene el primer nombre de pila y el primer apellido
    completos y no tiene ningún token que no aparezca en el nombre del investigador ('Nombre Apellido1' vale;
    'María Lourdes Ramírez' no casa con 'Rubio, María Lourdes'). Sin coma, se exigen todos los tokens (>=2).
    """
    parts = split_name(normalized_name)
    raw = [t for t in normalized_name.replace(",", " ").split() if t not in PARTICLES]
    raw = [w for t in raw for w in ABBREV.get(t, t).split()]
    return any(_compatible_one(parts, raw, c) for c in candidate_names)


# --------------------------------------------------------------------------------------------------------------
# Cliente OpenAlex
# --------------------------------------------------------------------------------------------------------------
class OpenAlex:
    """Cliente mínimo con polite pool, pausa entre peticiones y reintentos en 429/5xx."""

    def __init__(self, client: httpx.Client | None = None, delay: float = 0.15, retries: int = 4):
        self.client = client or httpx.Client(timeout=30, headers={"User-Agent": "gpr-pipeline (OpenAlex enrich)"})
        self.delay = delay
        self.retries = retries
        self.params: dict[str, str] = {}
        if mailto := os.environ.get("OPENALEX_MAILTO"):
            self.params["mailto"] = mailto
        if key := os.environ.get("OPENALEX_API_KEY"):
            self.params["api_key"] = key
        self.requests = 0
        # Caché en disco: si se agota el presupuesto diario, al relanzar no se repiten consultas ya hechas.
        self.cache: sqlite3.Connection | None = None
        if cache_path := os.environ.get("OPENALEX_CACHE", "data/cache/openalex.sqlite"):
            if cache_path != "off" and client is None:
                Path(cache_path).parent.mkdir(parents=True, exist_ok=True)
                self.cache = sqlite3.connect(cache_path)
                self.cache.execute("CREATE TABLE IF NOT EXISTS resp (k TEXT PRIMARY KEY, v TEXT)")

    def get(self, path: str, **params) -> dict:
        key = path + "?" + json.dumps(params, sort_keys=True)
        if self.cache is not None:
            row = self.cache.execute("SELECT v FROM resp WHERE k = ?", (key,)).fetchone()
            if row:
                return json.loads(row[0])
        data = self._fetch(path, **params)
        if self.cache is not None:
            self.cache.execute("INSERT OR REPLACE INTO resp VALUES (?, ?)", (key, json.dumps(data)))
            self.cache.commit()
        return data

    def _fetch(self, path: str, **params) -> dict:
        for attempt in range(self.retries + 1):
            time.sleep(self.delay)
            self.requests += 1
            try:
                r = self.client.get(f"{API}{path}", params={**params, **self.params})
            except httpx.TransportError:  # cortes de red puntuales: reintentar
                time.sleep(min(60, 2 ** (attempt + 1)))
                continue
            if r.status_code == 429 or r.status_code >= 500:
                time.sleep(min(60, 2 ** (attempt + 1)))
                continue
            r.raise_for_status()
            return r.json()
        raise RuntimeError(f"OpenAlex sin respuesta tras {self.retries} reintentos: {path}")


def short_id(url: str) -> str:
    return url.rstrip("/").rsplit("/", 1)[-1]


def match_researcher(oa: OpenAlex, r: dict, ror: str) -> AuthorMatch | None:
    base = {"university_code": r["university_code"], "researcher_key": r["researcher_key"]}
    if orcid := (r.get("orcid") or "").strip():
        orcid = orcid.rsplit("/", 1)[-1]
        try:
            a = oa.get(f"/authors/orcid:{orcid}", select="id,display_name,works_count")
        except httpx.HTTPStatusError:
            a = None
        if a:
            return AuthorMatch(**base, openalex_author_id=short_id(a["id"]), method="orcid",
                               display_name=a["display_name"], works_count=a.get("works_count") or 0)  # fmt: skip
    parts = split_name(r["normalized_name"])
    key = parts[0][0] if parts else _norm(r["normalized_name"]).replace(",", " ").split()[0]
    if ror not in _INDEX_FAILED:
        try:
            return pick_author(r, institution_index(oa, ror).get(key, []), base)
        except httpx.HTTPStatusError as exc:
            # SCRUM-144: sin clave, OpenAlex corta el listado completo de autores de instituciones grandes
            # (401/403 al agotar el cupo gratuito). Plan B: una búsqueda por nombre por investigador.
            if exc.response.status_code not in (401, 403):
                raise
            _INDEX_FAILED.add(ror)
    return pick_author(r, search_candidates(oa, r["normalized_name"], ror), base)


def search_candidates(oa: OpenAlex, name: str, ror: str) -> list[dict]:
    """Autores de la institución cuyo nombre se parece a `name` (una búsqueda por investigador)."""
    query = " ".join(t for t in _norm(name).replace(",", " ").split() if len(t) > 1)
    data = oa.get(
        "/authors",
        search=query,
        filter=f"affiliations.institution.ror:{ror}",
        select="id,display_name,display_name_alternatives,works_count",
        per_page="25",
    )
    return data.get("results", [])


_INDEX: dict[tuple[int, str], dict[str, list[dict]]] = {}
_INDEX_FAILED: set[str] = set()


def institution_index(oa: OpenAlex, ror: str) -> dict[str, list[dict]]:
    """Todos los autores de la institución (listado paginado a 0,0001 $/página de 200, frente a 0,001 $ por
    búsqueda), indexados por cada token de sus nombres para casar localmente sin una búsqueda por investigador."""
    ck = (id(oa), ror)
    if ck in _INDEX:
        return _INDEX[ck]
    index: dict[str, list[dict]] = defaultdict(list)
    cursor = "*"
    while cursor:
        data = oa.get(
            "/authors",
            filter=f"affiliations.institution.ror:{ror}",
            select="id,display_name,display_name_alternatives,works_count",
            per_page="200",
            cursor=cursor,
        )
        for a in data.get("results", []):
            tokens = set()
            for n in [a["display_name"], *(a.get("display_name_alternatives") or [])]:
                tokens.update(t for t in _norm(n).replace(",", " ").split() if len(t) > 1)
            for t in tokens:
                index[t].append(a)
        cursor = (data.get("meta") or {}).get("next_cursor") if data.get("results") else None
    _INDEX[ck] = index
    return index


def _same_person_fragments(normalized_name: str) -> bool:
    """Nombre sin coma con >=3 tokens significativos: un candidato compatible debe contenerlos todos."""
    if "," in normalized_name:  # split_name ya interpreta nombres sin coma desde SCRUM-147
        return False
    return len([t for t in normalized_name.split() if t not in PARTICLES]) >= 3


def pick_author(r: dict, results: list[dict], base: dict | None = None) -> AuthorMatch | None:
    """Elige el único candidato compatible. Con 0 o >=2 compatibles no se casa (cero falsos positivos)."""
    base = base or {"university_code": r["university_code"], "researcher_key": r["researcher_key"]}
    ok = [
        a for a in results
        if name_compatible(r["normalized_name"], [a["display_name"], *(a.get("display_name_alternatives") or [])])
    ]  # fmt: skip
    if len(ok) > 1 and _same_person_fragments(r["normalized_name"]):
        # SCRUM-148: OpenAlex parte a veces un mismo autor en varios perfiles. Si el nombre no lleva coma
        # (p. ej. UPM, «Nombre Apellido1 Apellido2») todos los candidatos contienen ya *todos* sus tokens
        # (>=3): son fragmentos de la misma persona y se toma el perfil con más trabajos.
        # Tras SCRUM-147 también casan perfiles sin el 2º apellido: se prefieren los que tienen el nombre completo.
        tokens = {t for t in _norm(r["normalized_name"]).split() if t not in PARTICLES}
        full = [a for a in ok if tokens <= set(_norm(a["display_name"]).split())]
        ok = [max(full or ok, key=lambda a: a.get("works_count") or 0)]
    if len(ok) != 1:
        return None
    a = ok[0]
    return AuthorMatch(**base, openalex_author_id=short_id(a["id"]), method="name+ror",
                       display_name=a["display_name"], works_count=a.get("works_count") or 0)  # fmt: skip


def parse_work(w: dict, retrieved_at: datetime) -> PublicationRecord | None:
    title = (w.get("display_name") or w.get("title") or "").strip()
    if not title or not w.get("id"):
        return None
    doi = w.get("doi")
    doi = re.sub(r"^https?://(dx\.)?doi\.org/", "", doi).lower() if doi else None
    loc = w.get("primary_location") or {}
    venue = (loc.get("source") or {}).get("display_name")
    topics = "; ".join(t["display_name"] for t in (w.get("topics") or [])[:5] if t.get("display_name")) or None
    oid = short_id(w["id"])
    return PublicationRecord(
        openalex_id=oid, doi=doi, title=title, year=w.get("publication_year"), venue=venue,
        pub_type=w.get("type"), cited_by_count=w.get("cited_by_count") or 0, topics=topics,
        url=loc.get("landing_page_url") or w.get("doi") or w["id"],
        source_url=f"{API}/works/{oid}", retrieved_at=retrieved_at,
    )  # fmt: skip


def author_position(w: dict, author_id: str) -> int | None:
    for i, a in enumerate(w.get("authorships") or [], start=1):
        if short_id((a.get("author") or {}).get("id") or "") == author_id:
            return i
    return None


def fetch_works(oa: OpenAlex, author_id: str, since_year: int) -> list[dict]:
    works, cursor = [], "*"
    while cursor:
        data = oa.get(
            "/works",
            filter=f"author.id:{author_id},from_publication_date:{since_year}-01-01",
            select=WORK_FIELDS,
            per_page="200",
            cursor=cursor,
        )
        works.extend(data.get("results", []))
        cursor = (data.get("meta") or {}).get("next_cursor") if data.get("results") else None
    return works


# --------------------------------------------------------------------------------------------------------------
# Orquestación
# --------------------------------------------------------------------------------------------------------------
def _read(path: Path) -> list[dict]:
    with path.open(encoding="utf-8") as fh:
        return list(csv.DictReader(fh))


def latest_dataset() -> Path:
    dirs = sorted(p for p in DATASETS.iterdir() if (p / "manifest.json").exists())
    if not dirs:
        raise SystemExit("No hay datasets en data/dataset/.")
    return dirs[-1]


def enrich(
    dataset: Path,
    oa: OpenAlex,
    *,
    universities: set[str] | None = None,
    limit: int | None = None,
    since_year: int | None = None,
    out_dir: Path | None = None,
    now: datetime | None = None,
    log: Callable[[str], None] = print,
) -> dict:
    now = now or datetime.now(UTC)
    since_year = since_year or date.today().year - YEARS_BACK
    out_dir = out_dir or dataset
    rors = {u["code"]: u["ror_id"] for u in _read(dataset / "universities.csv") if u.get("ror_id")}
    researchers = [
        r for r in _read(dataset / "researchers.csv")
        if (not universities or r["university_code"] in universities) and r["university_code"] in rors
    ]  # fmt: skip
    if limit:
        researchers = researchers[:limit]
    memberships = defaultdict(set)
    for m in _read(dataset / "memberships.csv"):
        memberships[(m["university_code"], m["researcher_key"])].add(m["group_external_id"])

    matches: list[AuthorMatch] = []
    pubs: dict[str, PublicationRecord] = {}
    rp: dict[tuple, ResearcherPublication] = {}
    gp: dict[tuple, GroupPublication] = {}
    years: dict[tuple, dict[str, int | None]] = defaultdict(dict)
    failures, aborted = 0, None
    for i, r in enumerate(researchers, 1):
        # SCRUM-147: un fallo persistente de OpenAlex (cupo diario agotado) ya no tira toda la ejecución sin
        # escribir nada: se salta el investigador y, tras MAX_FAILURES seguidos, se para y se escribe lo obtenido.
        # Al relanzar, la caché en disco evita repetir lo ya consultado.
        try:
            m = match_researcher(oa, r, rors[r["university_code"]])
            works = fetch_works(oa, m.openalex_author_id, since_year) if m else []
            failures = 0
        except (RuntimeError, httpx.HTTPError) as exc:
            failures += 1
            log(f"[{i}/{len(researchers)}] {r['full_name']}: ERROR {exc}")
            if failures >= MAX_FAILURES:
                aborted = f"parado en {i}/{len(researchers)} tras {failures} fallos seguidos de OpenAlex"
                log(aborted)
                break
            continue
        log(f"[{i}/{len(researchers)}] {r['full_name']}: {m.display_name + ' ' + m.openalex_author_id if m else '-'}")
        if not m:
            continue
        matches.append(m)
        for w in works:
            p = parse_work(w, now)
            if not p:
                continue
            pubs.setdefault(p.openalex_id, p)
            rp[(r["university_code"], r["researcher_key"], p.openalex_id)] = ResearcherPublication(
                university_code=r["university_code"], researcher_key=r["researcher_key"], openalex_id=p.openalex_id,
                author_position=author_position(w, m.openalex_author_id), source_url=p.source_url, retrieved_at=now,
            )  # fmt: skip
            for g in memberships[(r["university_code"], r["researcher_key"])]:
                gp[(r["university_code"], g, p.openalex_id)] = GroupPublication(
                    university_code=r["university_code"], group_external_id=g, openalex_id=p.openalex_id,
                    source_url=p.source_url, retrieved_at=now,
                )  # fmt: skip
                years[(r["university_code"], g)][p.openalex_id] = p.year

    # DOI único en la tabla: si dos trabajos de OpenAlex comparten DOI, el segundo va sin DOI.
    seen_doi: set[str] = set()
    for p in pubs.values():
        if p.doi in seen_doi:
            p.doi = None
        elif p.doi:
            seen_doi.add(p.doi)

    stats = [
        {"university_code": u, "group_external_id": g, "n_works": len(ws),
         "last_year": max((y for y in ws.values() if y), default=None)}
        for (u, g), ws in sorted(years.items())
    ]  # fmt: skip
    rows = {
        "publications": [p.model_dump(mode="json") for p in pubs.values()],
        "publications_researchers": [x.model_dump(mode="json") for x in rp.values()],
        "publications_groups": [x.model_dump(mode="json") for x in gp.values()],
        "publications_authors": [x.model_dump(mode="json") for x in matches],
        "publications_group_stats": stats,
    }
    out_dir.mkdir(parents=True, exist_ok=True)
    checksums = {}
    for kind, cols in COLUMNS.items():
        path = out_dir / f"{kind}.csv"
        with path.open("w", encoding="utf-8", newline="") as fh:
            w = csv.DictWriter(fh, fieldnames=cols)
            w.writeheader()
            w.writerows(rows[kind])
        checksums[path.name] = hashlib.sha256(path.read_bytes()).hexdigest()
    by_univ = {}
    for code in sorted({r["university_code"] for r in researchers}):
        n = sum(1 for r in researchers if r["university_code"] == code)
        k = sum(1 for m in matches if m.university_code == code)
        by_univ[code] = {"researchers": n, "matched": k, "match_rate": round(k / n, 3) if n else 0}
    manifest = {
        "source": "openalex",
        "generated_at": now.isoformat(),
        "since_year": since_year,
        "researchers": len(researchers),
        "complete": aborted is None,
        "aborted": aborted,
        "matched": len(matches),
        "match_rate": round(len(matches) / len(researchers), 3) if researchers else 0,
        "match_methods": {k: sum(1 for m in matches if m.method == k) for k in ("orcid", "name+ror")},
        "by_university": by_univ,
        "counts": {k: len(v) for k, v in rows.items()},
        "groups_with_publications": len(stats),
        "api_requests": oa.requests,
        "sha256": checksums,
    }
    (out_dir / "publications_manifest.json").write_text(json.dumps(manifest, indent=2, ensure_ascii=False) + "\n")
    return manifest


def main(argv: list[str] | None = None) -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--date", help="carpeta de data/dataset/ (por defecto, la más reciente)")
    ap.add_argument("--universities", help="códigos separados por comas (p. ej. UC3M,UPV)")
    ap.add_argument("--limit", type=int, help="máximo de investigadores (pruebas)")
    ap.add_argument("--since-year", type=int, help=f"por defecto, hace {YEARS_BACK} años")
    ap.add_argument("--out-dir", help="carpeta de salida (por defecto, la del dataset); útil para pruebas")
    args = ap.parse_args(argv)
    dataset = DATASETS / args.date if args.date else latest_dataset()
    univs = {u.strip().upper() for u in args.universities.split(",")} if args.universities else None
    m = enrich(dataset, OpenAlex(), universities=univs, limit=args.limit, since_year=args.since_year,
               out_dir=Path(args.out_dir) if args.out_dir else None)  # fmt: skip
    print(json.dumps({k: v for k, v in m.items() if k != "sha256"}, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
