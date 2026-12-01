"""Operación (SCRUM-112): /ready y logging estructurado en JSON.

- `/ready`: listo para recibir tráfico si la BD responde (SELECT 1, timeout corto) y el LLM está configurado
  (solo se mira que haya clave; no se llama a la API). 200 o 503 con el detalle de cada comprobación.
- Middleware de acceso: una línea JSON por petición con request_id (cabecera X-Request-ID entrante o uuid4,
  devuelta en la respuesta), método, endpoint (plantilla de ruta), status_code, duration_ms y error_type.
  Nunca se registran cuerpos, query strings, cabeceras ni claves.
- Nivel de log por la variable de entorno LOG_LEVEL (INFO por defecto).
"""

from __future__ import annotations

import json
import logging
import os
import re
import sys
import time
import uuid
from datetime import UTC, datetime

from fastapi import APIRouter, FastAPI, Request
from fastapi.responses import JSONResponse

access_log = logging.getLogger("gpr.access")
router = APIRouter(tags=["ops"])

_REQUEST_ID_RE = re.compile(r"^[A-Za-z0-9._-]{1,128}$")
_EXTRA_FIELDS = ("request_id", "method", "endpoint", "status_code", "duration_ms", "error_type")


class JsonFormatter(logging.Formatter):
    def format(self, record: logging.LogRecord) -> str:
        data = {
            "ts": datetime.fromtimestamp(record.created, UTC).isoformat(timespec="milliseconds"),
            "level": record.levelname,
            "logger": record.name,
            "msg": record.getMessage(),
        }
        for key in _EXTRA_FIELDS:
            if (value := getattr(record, key, None)) is not None:
                data[key] = value
        if record.exc_info:
            data["error_type"] = data.get("error_type") or record.exc_info[0].__name__
        return json.dumps(data, ensure_ascii=False)


def configure_logging() -> None:
    """Handler JSON en stdout para los loggers de la app (`gpr`, `gpr.*`). Idempotente."""
    level = os.getenv("LOG_LEVEL", "INFO").upper()
    logger = logging.getLogger("gpr")
    logger.setLevel(level if level in logging.getLevelNamesMapping() else "INFO")
    if not any(getattr(h, "_gpr_json", False) for h in logger.handlers):
        handler = logging.StreamHandler(sys.stdout)
        handler.setFormatter(JsonFormatter())
        handler._gpr_json = True  # type: ignore[attr-defined]
        logger.addHandler(handler)
        logger.propagate = False


def install(app: FastAPI) -> None:
    configure_logging()

    @app.middleware("http")
    async def _access_log(request: Request, call_next):
        incoming = request.headers.get("x-request-id", "")
        request_id = incoming if _REQUEST_ID_RE.match(incoming) else uuid.uuid4().hex
        request.state.request_id = request_id
        start = time.perf_counter()
        status, error_type = 500, None
        try:
            response = await call_next(request)
            status = response.status_code
            response.headers["X-Request-ID"] = request_id
            return response
        except Exception as exc:
            error_type = type(exc).__name__
            raise
        finally:
            route = request.scope.get("route")
            access_log.log(
                logging.ERROR if status >= 500 else logging.INFO,
                "request",
                extra={
                    "request_id": request_id,
                    "method": request.method,
                    "endpoint": getattr(route, "path", None) or "unmatched",
                    "status_code": status,
                    "duration_ms": round((time.perf_counter() - start) * 1000, 1),
                    "error_type": error_type,
                },
            )


@router.get("/ready", summary="Listo para recibir tráfico (BD y LLM)")
def ready(request: Request) -> JSONResponse:
    checks: dict[str, str] = {}
    pool = request.app.state.pool
    if pool is None:
        checks["db"] = "not_configured"
    else:
        try:
            with pool.connection(timeout=2) as conn:
                conn.execute("SELECT 1")
            checks["db"] = "ok"
        except Exception as exc:
            checks["db"] = f"error: {type(exc).__name__}"
    settings = request.app.state.settings
    checks["llm"] = "configured" if (settings.gemini_api_key or settings.deepseek_api_key) else "not_configured"
    ok = all(v in ("ok", "configured") for v in checks.values())
    return JSONResponse(
        status_code=200 if ok else 503, content={"status": "ready" if ok else "not_ready", "checks": checks}
    )
