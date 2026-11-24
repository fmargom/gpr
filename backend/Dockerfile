# Imagen del backend FastAPI para Render (SCRUM-72). Contexto de build: raíz del repositorio.
#   docker build -f backend/Dockerfile -t gpr-api .
#   docker run --rm -p 8000:8000 -e DATABASE_URL=... gpr-api
FROM python:3.11-slim

COPY --from=ghcr.io/astral-sh/uv:0.11.20 /uv /usr/local/bin/uv

ENV UV_COMPILE_BYTECODE=1 \
    UV_LINK_MODE=copy \
    UV_PYTHON_DOWNLOADS=never \
    PYTHONUNBUFFERED=1 \
    PATH="/app/.venv/bin:$PATH" \
    APP_ENV=prod

WORKDIR /app

# Dependencias primero (capa cacheable), exactamente las de uv.lock y sin las de desarrollo
COPY pyproject.toml uv.lock ./
RUN uv sync --frozen --no-dev --no-install-project

COPY backend ./backend
# El backend reutiliza la validación de códigos de universidad de connectors/models.py, que lee data/universities.csv.
COPY connectors ./connectors
COPY data/universities.csv ./data/universities.csv

# Modelo de embeddings de las consultas (SCRUM-45): ~125 MB, revisión fijada en backend/app/embeddings.py.
# Se descarga al construir la imagen para que el arranque no dependa de Hugging Face.
RUN python -m backend.app.embeddings --download quantized

RUN useradd --create-home --uid 10001 app
USER app

EXPOSE 8000
# Render inyecta PORT. --proxy-headers: Render termina TLS en su proxy.
CMD ["sh", "-c", "exec uvicorn backend.app.main:app --host 0.0.0.0 --port ${PORT:-8000} --proxy-headers --forwarded-allow-ips='*'"]
