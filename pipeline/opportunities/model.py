"""Modelo común de oportunidad y taxonomía (type, level, status) según la tabla `opportunity`."""

from __future__ import annotations

import re
import unicodedata
from dataclasses import asdict, dataclass, field
from datetime import UTC, date, datetime

TYPES = ("phd", "postdoc", "contract", "grant", "internship", "scholarship", "tfg", "tfm", "hosting_offer", "other")
STATUSES = ("open", "upcoming", "closed")


@dataclass
class OpportunityRecord:
    title: str
    url: str
    source: str
    source_url: str
    type: str = "other"
    organization: str | None = None
    description: str | None = None
    eligibility: str | None = None
    level: str | None = None
    location: str | None = None
    deadline: date | None = None
    status: str = "open"
    retrieved_at: datetime = field(default_factory=lambda: datetime.now(UTC))

    def __post_init__(self) -> None:
        if self.type not in TYPES:
            raise ValueError(f"type no válido: {self.type}")
        if self.status not in STATUSES:
            raise ValueError(f"status no válido: {self.status}")
        if not self.title.strip() or not self.url.startswith("http"):
            raise ValueError("title y url son obligatorios")

    def as_row(self) -> dict:
        row = asdict(self)
        row["deadline"] = self.deadline.isoformat() if self.deadline else None
        row["retrieved_at"] = self.retrieved_at.isoformat()
        return row


def norm(text: str | None) -> str:
    """Minúsculas sin acentos ni espacios repetidos (para clasificar por palabras clave)."""
    t = unicodedata.normalize("NFKD", text or "")
    t = "".join(c for c in t if not unicodedata.combining(c)).lower()
    return re.sub(r"\s+", " ", t).strip()


# Orden importa: la primera regla que casa decide (type, level).
_RULES: list[tuple[str, str, str | None]] = [
    (r"practicas|internship|becas? de colaboracion", "internship", "grado"),
    (r"\btfg\b|trabajos? (de )?fin(al)? de grado", "tfg", "grado"),
    (r"\btfm\b|trabajos? (de )?fin(al)? de master", "tfm", "master"),
    # SCRUM-129: ofertas de grupos/centros que acogen a investigadores (estancias, incorporación de talento)
    (
        r"ofertas? de acogida|grupos? de acogida|centros? de acogida|entidad(es)? de acogida|hosting offer|"
        r"host institution|expression of interest",
        "hosting_offer",
        None,
    ),
    (
        r"posdoctoral|postdoctoral|juan de la cierva|ramon y cajal|\bryc\b|atrae|beatriz galindo|margarita salas",
        "postdoc",
        "postdoc",
    ),
    (
        r"predoctoral|formacion de doctores|\bfpi\b|\bfpu\b|profesorado universitario|doctorados? industrial|"
        r"tesis doctoral|doctorand|estudiantes de doctorado|personal investigador en formacion",
        "phd",
        "doctorado",
    ),
    (r"torres quevedo|personal tecnico|tecnicos? de apoyo|contrat", "contract", None),
    (r"master", "scholarship", "master"),
    (r"\bbecas?\b|estudiantes|alumn|universitari", "scholarship", "grado"),
    (r"\bayudas?\b|subvencion", "grant", None),
]

# Palabras que indican que la convocatoria es para personas (estudiantes/investigadores).
RELEVANT = re.compile(
    r"predoctoral|posdoctoral|postdoctoral|doctorad|doctores|\bfpi\b|\bfpu\b|juan de la cierva|ramon y cajal|"
    r"torres quevedo|\bbecas?\b|practicas|\btfg\b|\btfm\b|trabajos? (de )?fin(al)? de|acogida|estudiantes|alumn|"
    r"personal investigador|"
    r"investigador(es|as)? en formacion|profesorado universitario|talento investigador|movilidad|estancias|"
    r"contratos? de investigador|contratacion de (personal )?investigador|atrae|beatriz galindo|margarita salas"
)
# Convocatorias que no son para personas aunque mencionen las palabras anteriores.
EXCLUDE = re.compile(
    r"\bconvenio\b|excluida de concurrencia|nominativa|concesion directa|transferencia|"
    r"premios? extraordinari|comedor|transporte escolar|libros de texto|ensenanzas? (no )?universitari|"
    r"bachillerato|formacion profesional|\beso\b|guarderia|escuela infantil|deportist|escuela taller|"
    r"concesion y denegacion|concesion/denegacion|resolucion de concesion|personal docente|personal de administracion"
)


def classify(title: str, extra: str = "") -> tuple[str, str | None]:
    t = norm(f"{title} {extra}")
    for pattern, typ, level in _RULES:
        if re.search(pattern, t):
            return typ, level
    return "other", None


def is_relevant(title: str) -> bool:
    t = norm(title)
    return bool(RELEVANT.search(t)) and not EXCLUDE.search(t)


def compute_status(
    start: date | None, deadline: date | None, today: date | None = None, fallback: str | None = None
) -> str:
    """open/upcoming/closed a partir del plazo; si faltan fechas, el estado que publique la fuente."""
    today = today or date.today()
    if deadline and deadline < today:
        return "closed"
    if start and start > today:
        return "upcoming"
    if deadline or start:
        return "open"
    return fallback if fallback in STATUSES else "open"
