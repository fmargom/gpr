"""Motor de recomendación (SCRUM-11): variables (SCRUM-46), ranking con score desglosado (SCRUM-47),
ajuste por perfil (SCRUM-48) y evidencia de cada recomendación (SCRUM-49).

El orden lo decide siempre este módulo, de forma determinista; el LLM no ordena ni añade grupos (D-06, D-20).

Variables (todas entre 0 y 1; documentadas en docs/desarrollo/recomendador.md):

| Variable   | Qué mide                                                                    | Fuente                         |
|------------|-----------------------------------------------------------------------------|--------------------------------|
| `semantic` | Similitud semántica entre el interés y las líneas/el grupo (coseno)         | embeddings en pgvector         |
| `lexical`  | Coincidencia de los términos de la consulta en las líneas y en el grupo     | `search_concepts`/`search_lexical` |
| `skills`   | Cuántas skills del perfil aparecen en las líneas del grupo (texto o sentido) | líneas + embeddings            |
| `location` | Encaje con la ciudad preferida y la movilidad del perfil                    | `university.city`              |

| `completeness` | Completitud de la ficha (descripción, área, web, acrónimo, líneas); peso 0 por defecto | `research_group` |
| `activity` | Actividad reciente: publicaciones (5 años) y proyectos vigentes (SCRUM-110), en percentil | `group_publication`, `group_project` |
| `opportunity_available` | Oportunidades abiertas vinculadas al grupo, según la cercanía del plazo (SCRUM-127) | `opportunity_group` |
| `capability_match` | Máxima similitud consulta ↔ capacidades/servicios/oferta del grupo (SCRUM-128); None sin capacidades | `capability` |

score = Σ pesoᵢ · variableᵢ / Σ pesoᵢ, solo sobre las variables aplicables con peso > 0: si el perfil no trae
skills o ubicación, esas variables no cuentan y su peso se reparte entre las demás. Pesos en `RankingWeights`
(configurables por entorno; ver docs/desarrollo/ranking.md).

Las estructuras generalistas (institutos, departamentos, centros: `group_type != 'group'`) multiplican el score
por STRUCTURE_FACTOR (SCRUM-109) para que no tapen a los grupos concretos; las aportaciones se escalan igual.
"""

from __future__ import annotations

import json
import logging
import math
import os
from collections.abc import Mapping
from dataclasses import dataclass, fields
from datetime import date
from typing import Literal

from pydantic import BaseModel, Field, field_validator

from .db import DatabaseUnavailable
from .embeddings import to_pgvector

log = logging.getLogger("gpr.ranking")

# --- Pesos del ranking (SCRUM-47, centralizados y configurables en SCRUM-50) ---------------------------------
# Único sitio donde se definen. Valores por defecto calibrados con el benchmark (docs/desarrollo/ranking.md) y
# sobrescribibles por entorno: GPR_RANK_W_<COMPONENTE> (p. ej. GPR_RANK_W_SEMANTIC=0.5) y
# GPR_RANK_STRUCTURE_FACTOR. Cualquier cambio de los valores por defecto sube WEIGHTS_BASE_VERSION.
WEIGHTS_BASE_VERSION = "w-2026.11-v7"
ENV_PREFIX = "GPR_RANK_W_"
COMPONENTS = (
    "semantic", "lexical", "skills", "location", "completeness", "activity", "opportunity_available",
    "capability_match",
)  # fmt: skip


@dataclass(frozen=True)
class RankingWeights:
    """Pesos de cada variable (se renormalizan sobre las aplicables) y factor por tipo de entidad (SCRUM-109)."""

    # v4 (SCRUM-110): los cuatro pesos de v3 (0,45/0,30/0,15/0,10) × 0,95 para dejar 0,05 a `activity`.
    # v5 (SCRUM-127): los pesos de v4 × 0,97 para dejar 0,03 a `opportunity_available`.
    # v6 (SCRUM-128): los pesos de v5 × 0,95 para dejar 0,05 a `capability_match`.
    # v7 (SCRUM-50/123, recalibrado con los datos reales de 10 universidades, docs/evaluacion/evaluacion-v1.md):
    # activity 0,046 → 0,02 y capability_match 0,05 → 0,10; los cuatro de v3 × 0,8515 para que sumen 1.
    semantic: float = 0.383175  # semántica : léxica = 3 : 2, la proporción con mejor P@5 y MRR (docs/evaluacion/)
    lexical: float = 0.25545
    skills: float = 0.127725
    location: float = 0.08515
    completeness: float = 0.0  # completitud de la ficha; 0 hasta poder calibrarla con BD (ver ranking.md)
    activity: float = 0.02  # actividad reciente (SCRUM-110): con datos reales favorecía a grupos activos poco afines
    opportunity_available: float = 0.0285  # oportunidades abiertas vinculadas (SCRUM-127): solo desempata
    capability_match: float = 0.10  # capacidades del grupo (SCRUM-128): v7 lo sube, mejora P@5/NDCG en el benchmark
    # Institutos, departamentos y centros cubren muchas líneas y casan con casi cualquier consulta (p. ej. VRAIN).
    # Su score se multiplica por este factor: 0,9 resta ~7 puntos a una estructura con 70 % (0,85 hasta v6).
    structure_factor: float = 0.9

    def __post_init__(self) -> None:
        for f in fields(self):
            v = getattr(self, f.name)
            if not math.isfinite(v) or v < 0:
                raise ValueError(f"peso {f.name} inválido: {v}")
        if self.structure_factor > 1:
            raise ValueError("structure_factor debe estar entre 0 y 1")
        if sum(self.weights().values()) == 0:
            raise ValueError("al menos un peso debe ser > 0")

    def weights(self) -> dict[str, float]:
        """Peso de cada variable (incluidas las de peso 0, que no puntúan)."""
        return {k: getattr(self, k) for k in COMPONENTS}

    @classmethod
    def from_env(cls, env: Mapping[str, str] | None = None) -> RankingWeights:
        env = os.environ if env is None else env
        overrides: dict[str, float] = {}
        for k in (*COMPONENTS, "structure_factor"):
            name = "GPR_RANK_STRUCTURE_FACTOR" if k == "structure_factor" else ENV_PREFIX + k.upper()
            raw = env.get(name)
            if raw is not None and raw.strip():
                try:
                    overrides[k] = float(raw)
                except ValueError as exc:
                    raise ValueError(f"{name} no es un número: {raw!r}") from exc
        return cls(**overrides)

    @property
    def version(self) -> str:
        """Versión base; con '+custom' si algún valor viene sobrescrito por entorno (trazabilidad)."""
        return WEIGHTS_BASE_VERSION if self == RankingWeights() else WEIGHTS_BASE_VERSION + "+custom"


RANKING = RankingWeights.from_env()
WEIGHTS_VERSION = RANKING.version
WEIGHTS: dict[str, float] = RANKING.weights()
STRUCTURE_FACTOR = RANKING.structure_factor
# Con varios conceptos ("IA" + "aeronáutica"), si algún grupo los cubre todos, los que cubren solo una parte
# (p. ej. IA aplicada a educación) se penalizan para no colarse por la similitud semántica general.
PARTIAL_COVERAGE_FACTOR = 0.8

# El modelo E5 da cosenos comprimidos (~0,75–0,90): se reescalan a 0–1 con estos dos puntos, medidos en el
# corpus (mediana de un grupo cualquiera ≈ 0,78; mejor grupo de las consultas del benchmark ≈ 0,85–0,88).
SEM_LOW, SEM_HIGH = 0.78, 0.88
SKILL_SEM_LOW, SKILL_SEM_HIGH = 0.80, 0.88
LEXICAL_HALF = 1.0  # score léxico de texto literal que equivale a 0,5 (saturación s / (s + 1))
SEM_CANDIDATES = 30
LEX_CANDIDATES = 50
MAX_SKILLS = 6
# Un grupo sin coincidencia de texto entra solo por similitud si supera SEM_ONLY_MIN. Si NINGÚN grupo coincide
# por texto, se exige una similitud claramente alta (SEM_ALONE_MIN): así una consulta ajena al catálogo no
# devuelve los "vecinos más cercanos" como si fueran recomendaciones (SCRUM-55).
SEM_ONLY_MIN = 0.82
SEM_ALONE_MIN = 0.85
AFFINITY_HIGH, AFFINITY_MEDIUM = 0.60, 0.40

CITIES = ("Valencia", "Madrid")
City = Literal["Valencia", "Madrid"]
Affinity = Literal["alta", "media", "baja"]


class Profile(BaseModel):
    """Perfil estructurado del usuario (SCRUM-52). Lo que el usuario no ha dicho es `null` o lista vacía."""

    interest_area: str | None = Field(default=None, max_length=300, description="Tema o área de interés")
    education: str | None = Field(default=None, max_length=200, description="Formación o titulación")
    skills: list[str] = Field(default_factory=list, description="Competencias o técnicas que domina")
    location: str | None = Field(default=None, max_length=120, description="Dónde vive o dónde prefiere investigar")
    preferred_cities: list[City] = Field(default_factory=list, description="Ciudades del catálogo que prefiere")
    mobility: bool | None = Field(default=None, description="¿Está dispuesto a cambiar de ciudad?")
    goal: str | None = Field(default=None, max_length=200, description="Objetivo: doctorado, TFM, colaboración…")

    @field_validator("interest_area", "education", "location", "goal", mode="before")
    @classmethod
    def _blank_is_null(cls, v):
        if v is None:
            return None
        v = " ".join(str(v).split())
        return v if v and v.lower() not in {"null", "none", "n/a", "desconocido", "unknown", "-"} else None

    @field_validator("skills", mode="before")
    @classmethod
    def _clean_skills(cls, v):
        out: list[str] = []
        for s in v or []:
            s = " ".join(str(s).split())[:60]
            if s and s.lower() not in {x.lower() for x in out}:
                out.append(s)
        return out[:12]

    @field_validator("preferred_cities", mode="before")
    @classmethod
    def _known_cities(cls, v):
        return [c for c in dict.fromkeys(v or []) if c in CITIES]


class Components(BaseModel):
    semantic: float | None = None
    lexical: float | None = None
    skills: float | None = None
    location: float | None = None
    completeness: float | None = None
    activity: float | None = None
    opportunity_available: float | None = None
    capability_match: float | None = None


class LineEvidence(BaseModel):
    line_id: int
    name: str
    score: float
    match: Literal["lexical", "semantic"] = "lexical"
    keywords: list[str] = Field(default_factory=list, description="Palabras clave de la línea que casan (SCRUM-136)")


class SkillEvidence(BaseModel):
    skill: str
    matched: bool
    score: float
    line: str | None = Field(default=None, description="Línea del grupo donde aparece o que más se le parece")


class LocationEvidence(BaseModel):
    city: str
    preferred: bool
    mobility: bool | None


class CapabilityEvidence(BaseModel):
    """Capacidad, servicio u oferta tecnológica del grupo que encaja con la consulta (SCRUM-128)."""

    capability_id: int
    name: str
    kind: str
    score: float
    match: Literal["lexical", "semantic"]
    source_url: str


class Evidence(BaseModel):
    """Por qué se recomienda el grupo: qué líneas coinciden, con qué intereses o skills, y la fuente oficial."""

    interest: str | None = None
    lines: list[LineEvidence] = []
    capabilities: list[CapabilityEvidence] = []
    skills: list[SkillEvidence] = []
    location: LocationEvidence | None = None
    source_url: str


def rescale(value: float | None, low: float, high: float) -> float:
    if value is None:
        return 0.0
    return max(0.0, min(1.0, (value - low) / (high - low)))


def lexical_component(score: float, n_concepts: int | None) -> float:
    """Normaliza el score léxico a 0–1. Con conceptos (search_concepts) el máximo teórico es k + 0,99."""
    if score <= 0:
        return 0.0
    if n_concepts:
        return min(1.0, score / (n_concepts + 0.99))
    return score / (score + LEXICAL_HALF)


def location_component(city: str, profile: Profile | None) -> float | None:
    """1 si el grupo está en una ciudad preferida. Si no: 0,5 con movilidad, 0,25 si no se sabe y 0 sin ella.
    None (no aplica) si el perfil no dice dónde quiere investigar."""
    if profile is None or not profile.preferred_cities:
        return None
    if city in profile.preferred_cities:
        return 1.0
    return 0.5 if profile.mobility is True else 0.0 if profile.mobility is False else 0.25


def completeness_component(row: dict) -> float:
    """Fracción de campos informativos presentes en la ficha: descripción, área, web propia, acrónimo y líneas."""
    keys = ("description", "area", "website", "acronym")
    present = sum(1 for k in keys if (row.get(k) or "").strip()) + (1 if row.get("n_lines") else 0)
    return present / (len(keys) + 1)


# --- Actividad investigadora (SCRUM-110) ----------------------------------------------------------------------
ACTIVITY_YEARS = 5  # publicaciones del año en curso y los 4 anteriores
ACTIVITY_DECAY = 0.8  # peso de una publicación por año de antigüedad (0,8^edad: la de hace 4 años vale 0,41)
ACTIVITY_CITES_CAP = 200  # tope de citas; bonus = ln(1 + min(citas, tope)) / ln(1 + tope) ∈ [0, 1]
ACTIVITY_PROJECT_WEIGHT = 3.0  # un proyecto vigente ≈ 3 publicaciones recientes
ACTIVITY_CORDIS_PRECISION = 0.7  # los vínculos grupo-proyecto de CORDIS aciertan ~73 % (docs/fuentes/cordis.md)
ACTIVITY_RECENT_PROJECT_YEARS = 2  # un proyecto terminado hace ≤ 2 años cuenta a la mitad
ACTIVITY_SQL = """
WITH c AS (SELECT id, university_id FROM research_group WHERE id = ANY(%(ids)s::bigint[])),
pub AS (
    SELECT gp.group_id,
           sum(power(%(decay)s::float8, %(year)s - p.year)
               * (1 + ln(1 + least(p.cited_by_count, %(cap)s)) / ln(1 + %(cap)s::float8))) AS pub_score
    FROM group_publication gp JOIN publication p ON p.id = gp.publication_id
    WHERE gp.group_id IN (SELECT id FROM c) AND p.year BETWEEN %(year)s - %(years)s + 1 AND %(year)s
    GROUP BY gp.group_id
),
proj AS (
    SELECT gj.group_id,
           sum(CASE WHEN pr.source = 'cordis' THEN %(cordis)s::float8 ELSE 1 END
               * CASE WHEN coalesce(pr.end_date, 'infinity') >= current_date THEN 1 ELSE 0.5 END) AS proj_score
    FROM group_project gj JOIN project pr ON pr.id = gj.project_id
    WHERE gj.group_id IN (SELECT id FROM c)
      AND coalesce(pr.end_date, 'infinity') >= current_date - make_interval(years => %(recent)s)
      AND coalesce(pr.start_date, current_date) <= current_date
    GROUP BY gj.group_id
),
cov AS (  -- universidades con algún dato de publicaciones o proyectos (cobertura de OpenAlex/CORDIS)
    SELECT u.university_id,
           EXISTS (SELECT 1 FROM group_publication x JOIN research_group g ON g.id = x.group_id
                   WHERE g.university_id = u.university_id)
           OR EXISTS (SELECT 1 FROM group_project x JOIN research_group g ON g.id = x.group_id
                      WHERE g.university_id = u.university_id) AS covered
    FROM (SELECT DISTINCT university_id FROM c) u
)
SELECT c.id AS group_id, coalesce(pub.pub_score, 0) AS pub_score, coalesce(proj.proj_score, 0) AS proj_score,
       cov.covered
FROM c JOIN cov USING (university_id)
LEFT JOIN pub ON pub.group_id = c.id LEFT JOIN proj ON proj.group_id = c.id
"""


def activity_raw(pub_score: float, proj_score: float) -> float:
    """Actividad bruta: publicaciones ponderadas + proyectos (cada uno vale ACTIVITY_PROJECT_WEIGHT)."""
    return float(pub_score or 0) + ACTIVITY_PROJECT_WEIGHT * float(proj_score or 0)


def activity_components(rows: list[Mapping]) -> dict[int, float | None]:
    """Normaliza la actividad a 0–1 por percentil dentro del lote de candidatos.

    - Universidad sin cobertura (ningún grupo suyo tiene publicaciones ni proyectos): None, la variable no aplica
      y su peso se reparte (no se penaliza la falta de datos de la fuente).
    - Universidad con cobertura y grupo sin actividad: 0.
    - Grupos con actividad > 0: percentil medio entre ellos, en (0, 1]; el más activo vale 1.
    """
    out: dict[int, float | None] = {}
    positive: list[tuple[int, float]] = []
    for r in rows:
        if not r["covered"]:
            out[r["group_id"]] = None
            continue
        raw = activity_raw(r["pub_score"], r["proj_score"])
        if raw > 0:
            positive.append((r["group_id"], raw))
        else:
            out[r["group_id"]] = 0.0
    values = sorted(v for _, v in positive)
    n = len(values)
    for gid, v in positive:
        below = sum(1 for x in values if x < v)
        equal = sum(1 for x in values if x == v)
        out[gid] = (below + equal) / n  # empates comparten el percentil más alto; mínimo 1/n > 0
    return out


# --- Oportunidades abiertas vinculadas (SCRUM-127) -----------------------------------------------------------
OPP_NEAR_DAYS = 14  # con menos de 2 semanas de plazo apenas da tiempo a preparar la solicitud
OPP_NEAR_FLOOR = 0.4  # valor de una convocatoria que cierra hoy
OPP_FAR_DAYS = 120  # más allá de ~4 meses la convocatoria es menos accionable
OPP_FAR_FLOOR = 0.5  # valor mínimo de una convocatoria lejana
OPP_FAR_SPAN = 245  # días desde OPP_FAR_DAYS hasta llegar a OPP_FAR_FLOOR (≈ 1 año de plazo)
OPP_NO_DEADLINE = 0.7  # sin plazo publicado: abierta, pero con incertidumbre
OPP_UPCOMING = 0.8  # aún no abierta (status 'upcoming'): factor adicional
OPPORTUNITY_SQL = """
SELECT og.group_id, o.status, (o.deadline - current_date) AS days
FROM opportunity_group og JOIN opportunity o ON o.id = og.opportunity_id
WHERE og.group_id = ANY(%(ids)s::bigint[]) AND o.status IN ('open', 'upcoming')
  AND (o.deadline IS NULL OR o.deadline >= current_date)
"""
OPPORTUNITY_COVERAGE_SQL = "SELECT EXISTS (SELECT 1 FROM opportunity_group) AS covered"


def deadline_factor(days: int | None) -> float:
    """Valor de una oportunidad según los días que quedan de plazo: 1 entre 2 semanas y 4 meses; menos si cierra
    muy pronto (poco margen) o si queda muy lejos (menos accionable); OPP_NO_DEADLINE si no hay plazo."""
    if days is None:
        return OPP_NO_DEADLINE
    if days < 0:
        return 0.0
    if days < OPP_NEAR_DAYS:
        return OPP_NEAR_FLOOR + (1 - OPP_NEAR_FLOOR) * days / OPP_NEAR_DAYS
    if days <= OPP_FAR_DAYS:
        return 1.0
    return max(OPP_FAR_FLOOR, 1 - (1 - OPP_FAR_FLOOR) * (days - OPP_FAR_DAYS) / OPP_FAR_SPAN)


def opportunity_components(ids: list[int], rows: list[Mapping], covered: bool) -> dict[int, float | None]:
    """`opportunity_available` de cada grupo: la mejor de sus oportunidades abiertas o próximas (0 si no tiene).

    Si no hay ningún vínculo oportunidad-grupo cargado (`covered` falso), la variable no aplica (None) para nadie
    y su peso se reparte: no se penaliza la falta de datos."""
    if not covered:
        return {g: None for g in ids}
    out: dict[int, float | None] = {g: 0.0 for g in ids}
    for r in rows:
        v = deadline_factor(r["days"]) * (OPP_UPCOMING if r["status"] == "upcoming" else 1.0)
        if v > (out.get(r["group_id"]) or 0.0):
            out[r["group_id"]] = v
    return out


# --- Capacidades (SCRUM-128) ----------------------------------------------------------------------------------
CAPABILITY_LEX_HALF = 0.1  # ts_rank de una capacidad que equivale a 0,5 (saturación r / (r + 0,1))
MAX_CAPABILITY_EVIDENCE = 3
CAPABILITY_SQL = (
    "SELECT group_id, capability_id, name, kind, source_url, sim, lex_rank "
    "FROM gpr_capability_hits(%s::extensions.vector, %s, %s::bigint[])"
)


def capability_components(rows: list[Mapping]) -> tuple[dict[int, float], dict[int, list[CapabilityEvidence]]]:
    """`capability_match` por grupo y evidencia.

    Valor = máximo, entre sus capacidades, de la similitud semántica reescalada (SEM_LOW–SEM_HIGH) y de la
    coincidencia léxica saturada. Los grupos sin capacidades no aparecen (la variable no aplica: None).
    Evidencia: primero las que casan por texto, después las de similitud ≥ SEM_LOW; como mucho 3.
    """
    value: dict[int, float] = {}
    hits: dict[int, list[CapabilityEvidence]] = {}
    for r in rows:
        gid = r["group_id"]
        lex = float(r["lex_rank"] or 0)
        lex_n = lex / (lex + CAPABILITY_LEX_HALF) if lex > 0 else 0.0
        sem = rescale(r["sim"], SEM_LOW, SEM_HIGH) if r["sim"] is not None else 0.0
        value[gid] = max(value.get(gid, 0.0), sem, lex_n)
        if lex > 0 or (r["sim"] is not None and r["sim"] >= SEM_LOW):
            hits.setdefault(gid, []).append(
                CapabilityEvidence(
                    capability_id=r["capability_id"],
                    name=r["name"],
                    kind=r["kind"],
                    score=round(max(sem, lex_n), 4),
                    match="lexical" if lex > 0 else "semantic",
                    source_url=r["source_url"],
                )
            )
    for gid, items in hits.items():
        items.sort(key=lambda c: (c.match != "lexical", -c.score, c.name))
        hits[gid] = items[:MAX_CAPABILITY_EVIDENCE]
    return value, hits


def combine(components: Components, weights: Mapping[str, float] | None = None) -> tuple[float, dict[str, float]]:
    """Score total y aportación de cada variable (las aportaciones suman el score).

    Solo cuentan las variables aplicables (no None) con peso > 0; su peso se renormaliza."""
    weights = WEIGHTS if weights is None else weights
    values = {k: getattr(components, k) for k in COMPONENTS}
    active = {k: v for k, v in values.items() if v is not None and weights.get(k, 0) > 0}
    total_weight = sum(weights[k] for k in active)
    if total_weight == 0:
        return 0.0, {}
    contributions = {k: weights[k] * v / total_weight for k, v in active.items()}
    return sum(contributions.values()), contributions


def structure_factor(group_type: str | None) -> float:
    """1 para un grupo de investigación; STRUCTURE_FACTOR para institutos, departamentos, centros u otros."""
    return 1.0 if group_type in (None, "group") else STRUCTURE_FACTOR


def apply_structure(total: float, contributions: dict[str, float], factor: float) -> tuple[float, dict[str, float]]:
    """Aplica el factor al score y a cada aportación, de modo que las aportaciones sigan sumando el score."""
    return total * factor, {k: v * factor for k, v in contributions.items()}


def affinity_of(score: float) -> Affinity:
    score = round(score, 2)  # la etiqueta se decide con el mismo porcentaje que ve el usuario
    return "alta" if score >= AFFINITY_HIGH else "media" if score >= AFFINITY_MEDIUM else "baja"


LEXICAL_SQL = """
SELECT group_id, group_name, acronym, group_type, university_code, university_name, city, official_url,
       score, matched_fields, matched_lines, total_count
FROM search_lexical(%(q)s, %(universities)s, %(cities)s, %(limit)s, %(offset)s, %(group_types)s)
"""
CONCEPTS_SQL = """
SELECT group_id, group_name, acronym, group_type, university_code, university_name, city, official_url,
       score, matched_fields, matched_lines, total_count
FROM search_concepts(%(concepts)s::jsonb, %(universities)s, %(cities)s, %(limit)s, %(group_types)s)
"""
SEMANTIC_SQL = """
SELECT group_id, group_name, acronym, group_type, university_code, university_name, city, official_url,
       score, matched_lines, total_count
FROM search_semantic_groups(%(vec)s::extensions.vector, %(universities)s::text[], %(cities)s::text[],
                            %(limit)s::int, %(offset)s::int, %(group_types)s::text[], %(min_score)s::real)
"""
COMPLETENESS_SQL = """
SELECT g.id AS group_id, g.description, g.area, g.website, g.acronym,
       (SELECT count(*) FROM research_line l WHERE l.group_id = g.id) AS n_lines
FROM research_group g WHERE g.id = ANY(%s::bigint[])
"""
SCORES_SQL = "SELECT group_id, score FROM gpr_semantic_scores(%s::extensions.vector, %s::bigint[])"
LINES_SQL = (
    "SELECT group_id, line_id, name, score FROM gpr_semantic_lines(%s::extensions.vector, %s::bigint[], %s::int)"
)
SKILL_TEXT_SQL = """
SELECT DISTINCT ON (l.group_id, s.ord) l.group_id, s.ord::int AS ord, l.name
FROM unnest(%(skills)s::text[]) WITH ORDINALITY AS s(term, ord)
JOIN research_line l ON l.search_tsv @@ gpr_term_tsquery(s.term)
WHERE l.group_id = ANY(%(ids)s::bigint[]) AND gpr_term_tsquery(s.term) IS NOT NULL
ORDER BY l.group_id, s.ord, ts_rank(l.search_tsv, gpr_term_tsquery(s.term)) DESC
"""


class Ranked(BaseModel):
    """Resultado del recomendador para un grupo (sin textos de presentación)."""

    group_id: int
    group_name: str
    acronym: str | None
    group_type: str
    university_code: str
    university_name: str
    city: str
    official_url: str
    score: float
    components: Components
    contributions: dict[str, float]
    structure_factor: float = 1.0
    matched_fields: list[str]
    evidence: Evidence


class RankResult(BaseModel):
    results: list[Ranked]
    total: int
    mode: Literal["lexical", "semantic", "hybrid"]
    weights_version: str = WEIGHTS_VERSION


def rank(
    pool,
    embedder,
    *,
    query: str,
    concepts: list[list[str]] | None = None,
    profile: Profile | None = None,
    universities: list[str] | None = None,
    cities: list[str] | None = None,
    group_types: list[str] | None = None,
    limit: int = 5,
    offset: int = 0,
) -> RankResult:
    """Candidatos (léxicos ∪ semánticos) -> variables -> score ponderado -> evidencia de los `limit` primeros.

    `embedder=None` (modelo no disponible) degrada a un ranking solo léxico.
    """
    if pool is None:
        raise DatabaseUnavailable("DATABASE_URL no configurada")
    filters = {"universities": universities, "cities": cities, "group_types": group_types}
    interest = (profile.interest_area if profile and profile.interest_area else query).strip()
    skills = (profile.skills if profile else [])[:MAX_SKILLS]
    try:
        with pool.connection() as conn:
            # 1. Candidatos léxicos: por conceptos (LLM) o, si no hay o no encuentran nada, por texto literal
            lex_rows: list[dict] = []
            n_concepts: int | None = None
            if concepts:
                params = {"concepts": json.dumps(concepts, ensure_ascii=False), "limit": LEX_CANDIDATES}
                lex_rows = conn.execute(CONCEPTS_SQL, params | filters).fetchall()
                n_concepts = len(concepts) if lex_rows else None
            if not lex_rows:
                params = {"q": query, "limit": LEX_CANDIDATES, "offset": 0}
                lex_rows = conn.execute(LEXICAL_SQL, params | filters).fetchall()
            candidates: dict[int, dict] = {r["group_id"]: dict(r) for r in lex_rows}
            lex_score = {r["group_id"]: lexical_component(r["score"], n_concepts) for r in lex_rows}
            coverage = {r["group_id"]: int(r["score"]) for r in lex_rows} if n_concepts else {}
            full_coverage = n_concepts is not None and n_concepts >= 2 and max(coverage.values()) >= n_concepts

            # 2. Candidatos semánticos y similitud de todos los candidatos
            sem_raw: dict[int, float] = {}
            sem_lines: dict[int, list[dict]] = {}
            vectors = None
            if embedder is not None:
                vectors = embedder.encode([interest, *skills], kind="query")
                qvec = to_pgvector(vectors[0])
                params = {"vec": qvec, "limit": SEM_CANDIDATES, "offset": 0, "min_score": SEM_LOW}
                for r in conn.execute(SEMANTIC_SQL, params | filters).fetchall():
                    sem_raw[r["group_id"]] = r["score"]
                    sem_lines[r["group_id"]] = r["matched_lines"] or []
                    if r["group_id"] not in candidates:
                        candidates[r["group_id"]] = dict(r) | {"matched_fields": [], "matched_lines": []}
                missing = [g for g in candidates if g not in sem_raw]
                if missing:
                    for r in conn.execute(SCORES_SQL, (qvec, missing)).fetchall():
                        sem_raw[r["group_id"]] = r["score"]
            ids = list(candidates)

            # 3. Skills del perfil: aparece el término en una línea (1,0) o se parece por significado
            skill_scores: dict[int, list[float]] = {g: [0.0] * len(skills) for g in ids}
            skill_line: dict[tuple[int, int], str] = {}
            if skills and ids:
                for r in conn.execute(SKILL_TEXT_SQL, {"skills": skills, "ids": ids}).fetchall():
                    skill_scores[r["group_id"]][r["ord"] - 1] = 1.0
                    skill_line[(r["group_id"], r["ord"] - 1)] = r["name"]
                if vectors is not None:
                    for k in range(len(skills)):
                        for r in conn.execute(SCORES_SQL, (to_pgvector(vectors[k + 1]), ids)).fetchall():
                            s = rescale(r["score"], SKILL_SEM_LOW, SKILL_SEM_HIGH)
                            if s > skill_scores[r["group_id"]][k]:
                                skill_scores[r["group_id"]][k] = s

            # 3b. Completitud de la ficha: solo si su peso está activo (evita la consulta extra)
            completeness: dict[int, float] = {}
            if WEIGHTS["completeness"] > 0 and ids:
                for r in conn.execute(COMPLETENESS_SQL, (ids,)).fetchall():
                    completeness[r["group_id"]] = completeness_component(dict(r))

            # 3c. Actividad investigadora (SCRUM-110): una sola consulta para todo el lote
            activity: dict[int, float | None] = {}
            if WEIGHTS["activity"] > 0 and ids:
                params = {
                    "ids": ids,
                    "year": date.today().year,
                    "years": ACTIVITY_YEARS,
                    "decay": ACTIVITY_DECAY,
                    "cap": ACTIVITY_CITES_CAP,
                    "cordis": ACTIVITY_CORDIS_PRECISION,
                    "recent": ACTIVITY_RECENT_PROJECT_YEARS,
                }
                activity = activity_components(conn.execute(ACTIVITY_SQL, params).fetchall())

            # 3d. Oportunidades abiertas vinculadas (SCRUM-127)
            opportunity: dict[int, float | None] = {}
            if WEIGHTS["opportunity_available"] > 0 and ids:
                covered = conn.execute(OPPORTUNITY_COVERAGE_SQL).fetchone()["covered"]
                rows = conn.execute(OPPORTUNITY_SQL, {"ids": ids}).fetchall() if covered else []
                opportunity = opportunity_components(ids, rows, covered)
            # 3d. Capacidades del grupo (SCRUM-128): una sola consulta para todo el lote
            cap_value: dict[int, float] = {}
            cap_hits: dict[int, list[CapabilityEvidence]] = {}
            if WEIGHTS["capability_match"] > 0 and ids:
                qvec_or_none = to_pgvector(vectors[0]) if vectors is not None else None
                cap_rows = conn.execute(CAPABILITY_SQL, (qvec_or_none, interest, ids)).fetchall()
                cap_value, cap_hits = capability_components(cap_rows)

            # 4. Score ponderado
            scored: list[tuple[float, Components, dict[str, float], dict]] = []
            sem_only_min = SEM_ONLY_MIN if lex_rows else SEM_ALONE_MIN
            for gid, row in candidates.items():
                lex = lex_score.get(gid, 0.0)
                raw = sem_raw.get(gid)
                if lex == 0 and (raw or 0) < sem_only_min:
                    continue  # ni texto ni similitud suficiente: no hay evidencia (SCRUM-55)
                comp = Components(
                    semantic=rescale(raw, SEM_LOW, SEM_HIGH) if embedder is not None else None,
                    lexical=lex,
                    skills=sum(skill_scores[gid]) / len(skills) if skills else None,
                    location=location_component(row["city"], profile),
                    completeness=completeness.get(gid) if WEIGHTS["completeness"] > 0 else None,
                    activity=activity.get(gid),
                    opportunity_available=opportunity.get(gid),
                    capability_match=cap_value.get(gid),
                )
                factor = structure_factor(row.get("group_type"))
                if full_coverage and coverage.get(gid, 0) < n_concepts:
                    factor *= PARTIAL_COVERAGE_FACTOR
                total, contrib = apply_structure(*combine(comp), factor)
                scored.append((total, comp, contrib, row))
            scored.sort(key=lambda x: (-x[0], x[3]["group_name"]))
            total_count = len(scored)
            page = scored[offset : offset + limit]

            # 5. Evidencia de los resultados que se devuelven
            page_ids = [row["group_id"] for *_, row in page]
            if vectors is not None and page_ids:
                need = [g for g in page_ids if g not in sem_lines]
                if need:
                    for r in conn.execute(LINES_SQL, (to_pgvector(vectors[0]), need, 3)).fetchall():
                        sem_lines.setdefault(r["group_id"], []).append(
                            {"line_id": r["line_id"], "name": r["name"], "score": r["score"]}
                        )
                for k in range(len(skills)):
                    need = [g for g in page_ids if (g, k) not in skill_line and skill_scores[g][k] > 0]
                    if need:
                        for r in conn.execute(LINES_SQL, (to_pgvector(vectors[k + 1]), need, 1)).fetchall():
                            skill_line[(r["group_id"], k)] = r["name"]
    except DatabaseUnavailable:
        raise
    except Exception as exc:  # psycopg / pool timeout
        raise DatabaseUnavailable(str(exc)) from exc

    results = []
    for total, comp, contrib, row in page:
        gid = row["group_id"]
        lines = [LineEvidence(**ml, match="lexical") for ml in (row.get("matched_lines") or [])[:3]]
        seen = {ln.line_id for ln in lines}
        for ml in sem_lines.get(gid, []):
            if len(lines) >= 3:
                break
            if ml["line_id"] not in seen:
                lines.append(LineEvidence(**ml, match="semantic"))
        results.append(
            Ranked(
                **{k: row[k] for k in ("group_id", "group_name", "acronym", "group_type", "university_code")},
                university_name=row["university_name"],
                city=row["city"],
                official_url=row["official_url"],
                score=round(total, 4),
                components=Components(**{k: None if v is None else round(v, 4) for k, v in comp.model_dump().items()}),
                contributions={k: round(v, 4) for k, v in contrib.items()},
                structure_factor=structure_factor(row.get("group_type")),
                matched_fields=row.get("matched_fields") or [],
                evidence=Evidence(
                    interest=interest,
                    lines=lines,
                    capabilities=cap_hits.get(gid, []),
                    skills=[
                        SkillEvidence(
                            skill=s,
                            matched=skill_scores[gid][k] >= 0.5,
                            score=round(skill_scores[gid][k], 4),
                            line=skill_line.get((gid, k)) if skill_scores[gid][k] >= 0.5 else None,
                        )
                        for k, s in enumerate(skills)
                    ],
                    location=(
                        LocationEvidence(
                            city=row["city"],
                            preferred=row["city"] in profile.preferred_cities,
                            mobility=profile.mobility,
                        )
                        if profile and profile.preferred_cities
                        else None
                    ),
                    source_url=row["official_url"],
                ),
            )
        )
    return RankResult(results=results, total=total_count, mode="lexical" if embedder is None else "hybrid")
