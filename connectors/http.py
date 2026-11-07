"""Cliente HTTP "educado" común a todos los conectores (SCRUM-30).

- User-Agent identificable con URL de contacto.
- Respeta robots.txt de cada host (se rechazan las URLs no permitidas).
- Rate limiting: como mínimo `min_interval` segundos entre peticiones al mismo host.
- Reintentos con backoff para 429 / 5xx / errores de red.
- Caché opcional en disco del HTML descargado (permite re-parsear sin volver a pedir).
"""

from __future__ import annotations

import hashlib
import logging
import ssl
import time
from pathlib import Path
from urllib.parse import urlsplit
from urllib.robotparser import RobotFileParser

import httpx
import truststore

log = logging.getLogger(__name__)

USER_AGENT = "GPR-research-bot/0.1 (academic project; +https://github.com/fmargom/gpr)"  # solo ASCII


class RobotsDisallowed(Exception):
    pass


class PoliteClient:
    def __init__(
        self,
        *,
        min_interval: float = 1.0,
        max_retries: int = 3,
        timeout: float = 30.0,
        cache_dir: Path | None = None,
        user_agent: str = USER_AGENT,
        host_intervals: dict[str, float] | None = None,
    ) -> None:
        self.min_interval = min_interval
        # Intervalos específicos por host (p.ej. uv.es devuelve 429 a 1 petición/s)
        self.host_intervals = {"www.uv.es": 3.0, **(host_intervals or {})}
        self.max_retries = max_retries
        self.cache_dir = cache_dir
        self.user_agent = user_agent
        self._client = httpx.Client(
            headers={"User-Agent": user_agent, "Accept-Language": "es,ca;q=0.8,en;q=0.5"},
            timeout=timeout,
            follow_redirects=True,
            # Almacén de certificados del sistema: tolera cadenas incompletas (p.ej. www.uc3m.es)
            verify=truststore.SSLContext(ssl.PROTOCOL_TLS_CLIENT),
        )
        self._last_request: dict[str, float] = {}
        self._robots: dict[str, RobotFileParser] = {}
        self.requests_made = 0

    # -- robots.txt -------------------------------------------------------------
    def _robots_for(self, url: str) -> RobotFileParser:
        parts = urlsplit(url)
        origin = f"{parts.scheme}://{parts.netloc}"
        if origin not in self._robots:
            rp = RobotFileParser()
            try:
                resp = self._request("GET", f"{origin}/robots.txt", check_robots=False)
                rp.parse(resp.text.splitlines() if resp.status_code == 200 else [])
            except httpx.HTTPError as exc:
                log.warning("No se pudo leer %s/robots.txt (%s): se asume permitido", origin, exc)
                rp.parse([])
            self._robots[origin] = rp
        return self._robots[origin]

    def allowed(self, url: str) -> bool:
        return self._robots_for(url).can_fetch(self.user_agent, url)

    # -- peticiones -------------------------------------------------------------
    def _interval(self, host: str) -> float:
        interval = self.host_intervals.get(host, self.min_interval)
        rp = self._robots.get(f"https://{host}") or self._robots.get(f"http://{host}")
        delay = rp.crawl_delay(self.user_agent) if rp else None
        return max(interval, float(delay or 0))

    def _throttle(self, host: str) -> None:
        wait = self._interval(host) - (time.monotonic() - self._last_request.get(host, 0.0))
        if wait > 0:
            time.sleep(wait)
        self._last_request[host] = time.monotonic()

    def _request(self, method: str, url: str, *, check_robots: bool = True, **kw) -> httpx.Response:
        if check_robots and not self.allowed(url):
            raise RobotsDisallowed(url)
        host = urlsplit(url).netloc
        for attempt in range(self.max_retries + 1):
            self._throttle(host)
            try:
                resp = self._client.request(method, url, **kw)
                self.requests_made += 1
            except httpx.TransportError as exc:
                if attempt == self.max_retries:
                    raise
                log.warning("Error de red en %s (%s); reintento %d", url, exc, attempt + 1)
            else:
                if resp.status_code not in (429, 500, 502, 503, 504) or attempt == self.max_retries:
                    return resp
                log.warning("HTTP %d en %s; reintento %d", resp.status_code, url, attempt + 1)
                retry_after = resp.headers.get("Retry-After", "")
                if retry_after.isdigit():
                    time.sleep(min(int(retry_after), 120))
                    continue
            time.sleep(5 * 2**attempt)
        raise RuntimeError("unreachable")

    def get_html(self, url: str) -> str:
        """GET con caché en disco. Lanza httpx.HTTPStatusError si la respuesta no es 2xx."""
        cache_file = None
        if self.cache_dir:
            cache_file = self.cache_dir / (hashlib.sha256(url.encode()).hexdigest()[:24] + ".html")
            if cache_file.exists():
                return cache_file.read_text(encoding="utf-8")
        resp = self._request("GET", url)
        resp.raise_for_status()
        text = resp.text
        if cache_file:
            cache_file.parent.mkdir(parents=True, exist_ok=True)
            cache_file.write_text(text, encoding="utf-8")
        return text

    def close(self) -> None:
        self._client.close()

    def __enter__(self) -> PoliteClient:
        return self

    def __exit__(self, *exc) -> None:
        self.close()
