"""POST /feedback (SCRUM-129, REC-10): valoración humana 👍/👎 de una recomendación.

Sin datos personales: no se guarda la IP ni ningún identificador de usuario. `session_hash` es un valor aleatorio
que genera el navegador por pestaña (solo sirve para agrupar votos de una visita). La IP se usa únicamente en memoria
para un límite de peticiones simple y nunca se persiste. No hay lectura pública: el resumen se obtiene con
`evaluation/feedback_report.py` (rol postgres).
"""

from __future__ import annotations

import threading
import time
from collections import deque
from typing import Literal

from fastapi import APIRouter, HTTPException, Request
from pydantic import BaseModel, Field, field_validator

from .ranking import WEIGHTS_VERSION
from .universities import get_pool

router = APIRouter(tags=["feedback"])

RATE_LIMIT = 30  # votos por IP...
RATE_WINDOW_S = 60.0  # ...por minuto


class RateLimiter:
    """Ventana deslizante en memoria por clave (IP). Suficiente para una sola instancia; no se persiste nada."""

    def __init__(self, limit: int = RATE_LIMIT, window_s: float = RATE_WINDOW_S, max_keys: int = 10_000):
        self.limit, self.window_s, self.max_keys = limit, window_s, max_keys
        self._hits: dict[str, deque[float]] = {}
        self._lock = threading.Lock()

    def allow(self, key: str, now: float | None = None) -> bool:
        now = time.monotonic() if now is None else now
        with self._lock:
            if len(self._hits) > self.max_keys:
                self._hits.clear()  # protección de memoria: se reinicia antes que crecer sin límite
            q = self._hits.setdefault(key, deque())
            while q and now - q[0] > self.window_s:
                q.popleft()
            if len(q) >= self.limit:
                return False
            q.append(now)
            return True


limiter = RateLimiter()


class FeedbackIn(BaseModel):
    query: str = Field(min_length=1, max_length=500, description="Consulta o perfil que originó la recomendación")
    group_id: int = Field(gt=0)
    rating: Literal[-1, 1]
    comment: str | None = Field(default=None, max_length=500)
    weights_version: str | None = Field(default=None, max_length=40, description="Por defecto, la versión actual")
    session_hash: str | None = Field(default=None, max_length=64, pattern=r"^[A-Za-z0-9_-]+$")

    @field_validator("query", "comment")
    @classmethod
    def _strip(cls, v: str | None) -> str | None:
        v = " ".join(v.split()) if v else v
        return v or None


class FeedbackOut(BaseModel):
    ok: bool = True


@router.post("/feedback", response_model=FeedbackOut, status_code=201, summary="Valorar una recomendación")
def post_feedback(body: FeedbackIn, request: Request) -> FeedbackOut:
    ip = request.client.host if request.client else "?"
    if not limiter.allow(ip):
        raise HTTPException(status_code=429, detail="Demasiadas valoraciones; prueba en un minuto")
    if body.query is None:
        raise HTTPException(status_code=422, detail="query vacía")
    with get_pool(request).connection() as conn:
        if conn.execute("SELECT 1 FROM research_group WHERE id = %s", (body.group_id,)).fetchone() is None:
            raise HTTPException(status_code=404, detail=f"Grupo {body.group_id} no encontrado")
        conn.execute(
            "INSERT INTO recommendation_feedback (query, group_id, rating, comment, weights_version, session_hash) "
            "VALUES (%s, %s, %s, %s, %s, %s)",
            (
                body.query,
                body.group_id,
                body.rating,
                body.comment,
                body.weights_version or WEIGHTS_VERSION,
                body.session_hash,
            ),
        )
    return FeedbackOut()
