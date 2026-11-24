"""Lectura de los datasets abiertos de CORDIS (SCRUM-105): proyectos y organizaciones de H2020 y Horizon Europe.

Fuente: ficheros CSV oficiales (data.europa.eu / cordis.europa.eu/data), no scraping HTML:
  https://cordis.europa.eu/data/cordis-HORIZONprojects-csv.zip   (Horizon Europe, 2021-2027)
  https://cordis.europa.eu/data/cordis-h2020projects-csv.zip     (Horizon 2020, 2014-2020)
Cada zip trae `project.csv` y `organization.csv` (separador ';', comillas dobles, UTF-8, decimales con coma).
Licencia: reutilización libre con cita (Decisión 2011/833/UE).
"""

from __future__ import annotations

import csv
import io
import re
import unicodedata
import zipfile
from collections.abc import Iterator
from datetime import date, datetime
from decimal import Decimal, InvalidOperation
from pathlib import Path

import httpx
from pydantic import BaseModel, ConfigDict

FRAMEWORKS = {
    "HORIZON": "https://cordis.europa.eu/data/cordis-HORIZONprojects-csv.zip",
    "H2020": "https://cordis.europa.eu/data/cordis-h2020projects-csv.zip",
}
PROJECT_URL = "https://cordis.europa.eu/project/id/{id}"

# PIC (Participant Identification Code, `organisationID` en CORDIS) de cada universidad del catálogo,
# comprobados a mano en los CSV de noviembre de 2026. CORDIS no publica ROR: el PIC es la clave fiable y el
# nombre normalizado (igual al de data/universities.csv) es la red de seguridad para códigos que falten aquí.
PICS = {
    "999864846": "UPV",  # UNIVERSITAT POLITECNICA DE VALENCIA
    "999953019": "UV",  # UNIVERSITAT DE VALENCIA
    "999899572": "UC3M",  # UNIVERSIDAD CARLOS III DE MADRID
    "999895886": "UA",  # UNIVERSIDAD DE ALICANTE
    "999974844": "UPM",  # UNIVERSIDAD POLITECNICA DE MADRID
    "999882015": "UGR",  # UNIVERSIDAD DE GRANADA
}

csv.field_size_limit(1 << 30)


class _Strict(BaseModel):
    model_config = ConfigDict(extra="forbid")


class ProjectRecord(_Strict):
    """Una fila de la tabla `project` (clave natural: source + external_id)."""

    source: str = "cordis"
    external_id: str  # id del grant en CORDIS, p. ej. '101069359'
    title: str
    acronym: str | None = None
    description: str | None = None  # `objective` de CORDIS
    programme: str  # 'HORIZON' | 'H2020'
    funding_scheme: str | None = None  # 'HORIZON-RIA', 'ERC-STG', ...
    start_date: date | None = None
    end_date: date | None = None
    budget_eur: Decimal | None = None  # totalCost
    url: str
    source_url: str
    retrieved_at: datetime


class Participation(_Strict):
    """Participación de una universidad del catálogo en un proyecto (trazabilidad, no va a la BD)."""

    university_code: str
    source: str = "cordis"
    external_id: str
    pic: str
    org_name: str
    role: str  # 'coordinator' | 'participant' (partner, beneficiary...) | 'unknown'
    ec_contribution: Decimal | None = None


def norm_name(s: str) -> str:
    s = unicodedata.normalize("NFKD", s.casefold())
    s = "".join(c for c in s if not unicodedata.combining(c))
    return " ".join(re.sub(r"[^a-z0-9 ]", " ", s).split())


def parse_decimal(s: str | None) -> Decimal | None:
    s = (s or "").strip().replace(",", ".")
    try:
        return Decimal(s) if s else None
    except InvalidOperation:
        return None


def parse_date(s: str | None) -> date | None:
    s = (s or "").strip()[:10]
    try:
        return date.fromisoformat(s) if s else None
    except ValueError:
        return None


def map_role(role: str | None) -> str:
    r = (role or "").strip().lower()
    if r == "coordinator":
        return "coordinator"
    return "participant" if r else "unknown"


def download(framework: str, cache_dir: Path, client: httpx.Client | None = None, force: bool = False) -> Path:
    """Descarga el zip del programa en `cache_dir` (no versionado) y devuelve su ruta."""
    cache_dir.mkdir(parents=True, exist_ok=True)
    path = cache_dir / Path(FRAMEWORKS[framework]).name
    if path.exists() and not force:
        return path
    client = client or httpx.Client(timeout=300, follow_redirects=True, headers={"User-Agent": "gpr-pipeline (CORDIS)"})
    with client.stream("GET", FRAMEWORKS[framework]) as r:
        r.raise_for_status()
        tmp = path.with_suffix(".part")
        with tmp.open("wb") as fh:
            for chunk in r.iter_bytes(1 << 20):
                fh.write(chunk)
    tmp.replace(path)
    return path


def read_csv(source: Path, name: str) -> Iterator[dict]:
    """Filas de `name` (project.csv / organization.csv) desde el zip o desde una carpeta ya extraída."""
    if source.is_dir():
        fh = (source / name).open(encoding="utf-8-sig", newline="")
    else:
        zf = zipfile.ZipFile(source)
        fh = io.TextIOWrapper(zf.open(name), encoding="utf-8-sig", newline="")
    with fh:
        yield from csv.DictReader(fh, delimiter=";")


def match_university(org: dict, names: dict[str, str]) -> str | None:
    """Código de universidad por PIC o, en su defecto, por nombre normalizado exacto (sin aproximaciones)."""
    pic = (org.get("organisationID") or "").strip()
    if pic in PICS:
        return PICS[pic]
    return names.get(norm_name(org.get("name") or ""))


def parse_participations(rows: Iterator[dict], names: dict[str, str], universities: set[str]) -> list[Participation]:
    out: dict[tuple[str, str], Participation] = {}
    for org in rows:
        code = match_university(org, names)
        if not code or code not in universities:
            continue
        p = Participation(
            university_code=code, external_id=org["projectID"].strip(), pic=(org.get("organisationID") or "").strip(),
            org_name=(org.get("name") or "").strip(), role=map_role(org.get("role")),
            ec_contribution=parse_decimal(org.get("ecContribution")),
        )  # fmt: skip
        key = (code, p.external_id)
        # Si la universidad figura dos veces en el mismo proyecto, prevalece el rol de coordinadora.
        if key not in out or p.role == "coordinator":
            out[key] = p
    return list(out.values())


def parse_project(row: dict, retrieved_at: datetime) -> ProjectRecord | None:
    pid, title = (row.get("id") or "").strip(), " ".join((row.get("title") or "").split())
    if not pid or not title:
        return None
    url = PROJECT_URL.format(id=pid)
    objective = " ".join((row.get("objective") or "").split()).strip('"') or None
    return ProjectRecord(
        external_id=pid, title=title, acronym=(row.get("acronym") or "").strip() or None, description=objective,
        programme=(row.get("frameworkProgramme") or "").strip() or "?",
        funding_scheme=(row.get("fundingScheme") or "").strip() or None,
        start_date=parse_date(row.get("startDate")), end_date=parse_date(row.get("endDate")),
        budget_eur=parse_decimal(row.get("totalCost")), url=url, source_url=url, retrieved_at=retrieved_at,
    )  # fmt: skip
