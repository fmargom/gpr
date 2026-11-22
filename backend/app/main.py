"""App FastAPI (SCRUM-57). Arranque local:

    uv run uvicorn backend.app.main:app --reload

Las lecturas de datos (universidades, grupos, detalle) las sirve la API REST de Supabase
(SCRUM-58); FastAPI solo expone la lógica propia: /search, /recommend, /chat y /report.
"""

from __future__ import annotations

import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from . import chat, compare, groups, network, opportunities, ops, recommend, report, search, universities
from .config import Settings, get_settings
from .db import DatabaseUnavailable, make_pool
from .embeddings import Embedder, EmbeddingService
from .llm import GeminiClient, LLMError

log = logging.getLogger("gpr")


def create_app(
    settings: Settings | None = None, llm: GeminiClient | None = None, embedder: Embedder | None = None
) -> FastAPI:
    settings = settings or get_settings()

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        pool = make_pool(settings)
        if pool is not None:
            pool.open(wait=False)
        app.state.pool = pool
        client = llm
        if client is None and settings.gemini_api_key:
            try:
                client = GeminiClient(settings)
            except LLMError as exc:
                log.warning("LLM desactivado: %s", exc)
        app.state.llm = client
        app.state.embeddings.warm_up()
        yield
        if pool is not None:
            pool.close()
        if client is not None and llm is None:
            client.close()

    app = FastAPI(title="GPR API", version="1.0.0", lifespan=lifespan)
    app.state.settings = settings
    ops.install(app)
    app.state.embeddings = EmbeddingService(
        enabled=settings.embeddings_enabled, threads=settings.embedding_threads, embedder=embedder
    )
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
        llm_state = "configured" if request.app.state.llm is not None else "not_configured"
        return {
            "status": "ok",
            "env": settings.app_env,
            "db": db,
            "llm": llm_state,
            "embeddings": request.app.state.embeddings.state,  # ready | loading | disabled | error
        }

    app.include_router(search.router)
    app.include_router(recommend.router)
    app.include_router(chat.router)
    app.include_router(report.router)
    app.include_router(ops.router)
    app.include_router(universities.router)
    app.include_router(compare.router)
    app.include_router(opportunities.router)
    app.include_router(network.router)
    app.include_router(groups.router)
    return app


app = create_app()
