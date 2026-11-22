"""Comprobación de URLs oficiales para la evaluación final (SCRUM-123).

Hace una petición HTTP HEAD por URL (con GET de respaldo si el servidor no admite HEAD), con timeout, un intervalo
mínimo entre peticiones al mismo host y una caché JSON en disco para no repetir comprobaciones recientes. Solo se
usa con `python -m evaluation.final --check-urls`; nunca en los tests ni en CI.
"""

from __future__ import annotations

import json
import time
from collections.abc import Callable, Iterable
from dataclasses import dataclass
from pathlib import Path
from urllib.parse import urlsplit

DEFAULT_CACHE = Path(__file__).resolve().parents[1] / "data" / "cache" / "url_check.json"
CACHE_TTL = 7 * 24 * 3600  # una semana


@dataclass(frozen=True)
class UrlStatus:
    url: str
    status: int | None  # código HTTP final; None si hubo error de red/timeout
    error: str | None = None

    @property
    def ok(self) -> bool:
        return self.status is not None and 200 <= self.status < 400


Fetch = Callable[[str, str], int]  # (método, url) -> código HTTP final (tras redirecciones)


def httpx_fetcher(timeout: float = 10.0) -> tuple[Fetch, Callable[[], None]]:
    """Cliente real: sigue redirecciones e identifica al bot con el User-Agent de los conectores."""
    import httpx

    from connectors.http import USER_AGENT

    client = httpx.Client(follow_redirects=True, timeout=timeout, headers={"User-Agent": USER_AGENT})

    def fetch(method: str, url: str) -> int:
        return client.request(method, url).status_code

    return fetch, client.close


def check_one(fetch: Fetch, url: str) -> UrlStatus:
    try:
        status = fetch("HEAD", url)
        if status in (403, 405, 501):  # hay servidores que no implementan o bloquean HEAD
            status = fetch("GET", url)
        return UrlStatus(url, status)
    except Exception as exc:  # timeout, DNS, TLS…
        return UrlStatus(url, None, type(exc).__name__)


def check_urls(
    urls: Iterable[str],
    fetch: Fetch,
    *,
    min_interval: float = 1.0,
    cache: dict | None = None,
    now: Callable[[], float] = time.time,
    sleep: Callable[[float], None] = time.sleep,
) -> list[UrlStatus]:
    """Comprueba cada URL una sola vez, respetando `min_interval` segundos entre peticiones al mismo host.
    `cache` ({url: {"status", "error", "checked_at"}}) se lee y se actualiza en el sitio."""
    cache = {} if cache is None else cache
    last_by_host: dict[str, float] = {}
    out = []
    for url in dict.fromkeys(urls):
        hit = cache.get(url)
        if hit and now() - hit.get("checked_at", 0) < CACHE_TTL:
            out.append(UrlStatus(url, hit.get("status"), hit.get("error")))
            continue
        host = urlsplit(url).netloc
        wait = last_by_host.get(host, -1e18) + min_interval - now()
        if wait > 0:
            sleep(wait)
        result = check_one(fetch, url)
        last_by_host[host] = now()
        cache[url] = {"status": result.status, "error": result.error, "checked_at": now()}
        out.append(result)
    return out


def load_cache(path: Path = DEFAULT_CACHE) -> dict:
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def save_cache(cache: dict, path: Path = DEFAULT_CACHE) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(cache, ensure_ascii=False, indent=0), encoding="utf-8")


def valid_ratio(results: list[UrlStatus]) -> float:
    return sum(r.ok for r in results) / len(results) if results else 0.0
