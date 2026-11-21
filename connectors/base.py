"""Interfaz común de conectores (SCRUM-30).

Cada universidad vive en `connectors/<universidad>/` con tres piezas:

- `extractor.py`: sabe QUÉ URLs pedir (descubrimiento) y las descarga con `PoliteClient`.
- `parser.py`:    funciones puras HTML -> dict. Sin red: se testean con fixtures guardados.
- `mapper.py`:    dict(s) parseados -> `GroupRecord` (formato normalizado común).

`Connector` orquesta las tres y es lo que usa `pipeline/scrape.py`.
"""

from __future__ import annotations

import importlib
import importlib.util
import logging
import pkgutil
from abc import ABC, abstractmethod
from collections.abc import Iterator
from dataclasses import dataclass, field

from .http import PoliteClient
from .models import GroupRecord

log = logging.getLogger(__name__)


@dataclass
class RunStats:
    discovered: int = 0
    ok: int = 0
    errors: list[tuple[str, str]] = field(default_factory=list)


class Connector(ABC):
    #: Código de universidad (coincide con university.code en la BD)
    code: str

    def __init__(self, client: PoliteClient) -> None:
        self.client = client
        self.stats = RunStats()

    @abstractmethod
    def discover(self) -> list[str]:
        """Devuelve las referencias (ids o URLs) de todos los grupos a extraer."""

    @abstractmethod
    def extract(self, ref: str) -> GroupRecord:
        """Descarga, parsea y mapea un grupo."""

    def run(self, limit: int | None = None) -> Iterator[GroupRecord]:
        refs = self.discover()
        self.stats.discovered = len(refs)
        log.info("[%s] %d grupos descubiertos", self.code, len(refs))
        for i, ref in enumerate(refs[:limit] if limit else refs, 1):
            try:
                record = self.extract(ref)
            except Exception as exc:  # un grupo roto no detiene el scraping
                log.exception("[%s] error en %s", self.code, ref)
                self.stats.errors.append((ref, repr(exc)))
                continue
            self.stats.ok += 1
            if i % 25 == 0:
                log.info("[%s] %d/%d", self.code, i, len(refs))
            yield record


def registry() -> dict[str, type[Connector]]:
    """Conectores disponibles por código, descubiertos automáticamente (SCRUM-126).

    Cada subpaquete `connectors/<code>/` con un `extractor.py` que defina una subclase de
    `Connector` con atributo `code` queda registrado sin tocar este fichero.
    """
    import connectors

    found: dict[str, type[Connector]] = {}
    for info in pkgutil.iter_modules(connectors.__path__):
        if not info.ispkg:
            continue
        name = f"connectors.{info.name}.extractor"
        if importlib.util.find_spec(name) is None:
            continue
        module = importlib.import_module(name)
        for obj in vars(module).values():
            if (
                isinstance(obj, type)
                and issubclass(obj, Connector)
                and obj is not Connector
                and isinstance(getattr(obj, "code", None), str)
            ):
                found[obj.code.upper()] = obj
    return dict(sorted(found.items()))


def get_connector(code: str, client: PoliteClient) -> Connector:
    connectors_by_code = registry()
    try:
        return connectors_by_code[code.upper()](client)
    except KeyError:
        raise KeyError(f"No hay conector para {code!r}; disponibles: {sorted(connectors_by_code)}") from None
