"""App FastAPI (SCRUM-57). Arranque local:

    uv run uvicorn backend.app.main:app --reload

Las lecturas de datos (universidades, grupos, detalle) las sirve la API REST de Supabase
(SCRUM-58); FastAPI solo expone la lógica propia: /search (y en Sprint 2 /recommend y /chat).
"""

from __future__ import annotations

import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from . import search
from .config import Settings, get_settings
from .db import DatabaseUnavailable, make_pool

log = logging.getLogger("gpr")


def create_app(settings: Settings | None = None) -> FastAPI:
    settings = settings or get_settings()

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        pool = make_pool(settings)
        if pool is not None:
            pool.open(wait=False)
        app.state.pool = pool
        yield
        if pool is not None:
            pool.close()

    app = FastAPI(title="GPR API", version="0.1.0", lifespan=lifespan)
    app.state.settings = settings
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins,
        allow_methods=["GET", "POST"],
        allow_headers=["Content-Type"],
    )

    @app.exception_handler(DatabaseUnavailable)
    async def _db_unavailable(_: Request, exc: DatabaseUnavailable):
        log.error("Base de datos no disponible: %s", exc)
        return JSONResponse(status_code=503, content={"detail": "Base de datos no disponible"})

    @app.get("/health", summary="Estado del servicio")
    def health(request: Request) -> dict:
        db = "not_configured"
        pool = request.app.state.pool
        if pool is not None:
            try:
                with pool.connection(timeout=3) as conn:
                    conn.execute("SELECT 1")
                db = "ok"
            except Exception:
                db = "error"
        return {"status": "ok", "env": settings.app_env, "db": db}

    app.include_router(search.router)
    return app


app = create_app()
