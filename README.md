# GPR — Descubrimiento de grupos y líneas de investigación

MVP para descubrir grupos y líneas de investigación de 3 universidades (UPV, UV, UC3M), con búsqueda léxica y semántica, recomendación explicable y asistente conversacional.

Jira: proyecto **SCRUM** · <https://fmargom.atlassian.net/jira/software/projects/SCRUM/boards/1/backlog>

## Estructura

```
backend/app/        API FastAPI: /health, /search, /recommend, /chat        SCRUM-57, 59, 79
connectors/         Conectores UPV, UV y UC3M (extractor/parser/mapper)     SCRUM-30..34
pipeline/           scrape -> build_dataset (limpieza) -> load; quality     SCRUM-35..40
evaluation/         Benchmark de 8 consultas + P@5, P@10 y MRR              SCRUM-75, 76
data/
  universities.csv  Universidades normalizadas con ROR                     SCRUM-37
  raw/<fecha>/      Salida cruda del scraping (JSONL) + manifiesto
  dataset/<fecha>/  Dataset versionado (CSV) + manifest.json con checksums
db/
  create_schema.sql Esquema MVP idempotente (PostgreSQL + pgvector)         SCRUM-28
  search.sql        Búsqueda léxica multicampo + filtros                   SCRUM-41, 42
  rls.sql           RLS y permisos de solo lectura para la Data API         SCRUM-58
  seed.sql          Datos sintéticos (3 universidades, 10 grupos, 30 líneas) SCRUM-29
docs/               Fuentes, modelo de datos, gestión, calidad, desarrollo
frontend/           Next.js (SCRUM-61 y siguientes)
tests/              pytest: parsers con fixtures HTML, pipeline, API, permisos
```

## Puesta en marcha (local)

Requisitos: [uv](https://docs.astral.sh/uv/), `psql` y Docker (o OrbStack).

```bash
uv sync                                    # Python 3.11 + dependencias
cp .env.example .env                       # y rellenar

# Postgres local con pgvector (la misma imagen que usa la CI)
docker run -d --name gpr-pg -e POSTGRES_PASSWORD=postgres -e POSTGRES_DB=gpr -p 55433:5432 pgvector/pgvector:pg16
export DATABASE_URL=postgresql://postgres:postgres@localhost:55433/gpr

make db-schema                             # esquema + búsqueda + RLS (idempotente)
make db-seed                               # o cargar el dataset real:
uv run python -m pipeline.load             # último data/dataset/<fecha>/

uv run uvicorn backend.app.main:app --reload
curl "localhost:8000/search?q=visión%20por%20computador&city=Valencia"
```

## Pipeline de datos

```bash
uv run python -m pipeline.scrape                         # ~40 min; respeta robots.txt y rate limit
uv run python -m pipeline.build_dataset --date AAAA-MM-DD   # limpieza + idioma -> CSV
uv run python -m pipeline.quality --date AAAA-MM-DD --check-urls 10
DATABASE_URL=... uv run python -m pipeline.load          # idempotente
```

## Evaluación

```bash
uv run python -m evaluation.run      # P@5, P@10 y MRR de la búsqueda sobre el benchmark (usa DATABASE_URL)
```

Criterio de anotación y resultados en [docs/evaluacion/benchmark.md](docs/evaluacion/benchmark.md).
Con `--system concepts` se evalúa la recuperación del asistente (Gemini + `search_concepts`).

API del backend (`/search`, `/recommend`, `/chat`): [docs/desarrollo/api-backend.md](docs/desarrollo/api-backend.md).

## Tests y calidad

```bash
docker exec gpr-pg psql -U postgres -c "CREATE DATABASE gpr_test"   # una vez
TEST_DATABASE_URL=postgresql://postgres:postgres@localhost:55433/gpr_test uv run pytest
uv run ruff check . && uv run ruff format --check .
```

Sin `TEST_DATABASE_URL`, los tests de base de datos se saltan. La CI (GitHub Actions) los ejecuta siempre contra `pgvector/pgvector:pg16`.

## Ramas y despliegue

Ver [docs/desarrollo/ramas.md](docs/desarrollo/ramas.md): `feature/*` → PR a `develop` (Dev) → PR a `main` (Prod, al final de cada sprint).

- Backend en Render (Dev y Prod): [docs/desarrollo/despliegue-backend.md](docs/desarrollo/despliegue-backend.md), `render.yaml` y `backend/Dockerfile`.
- Frontend en Vercel: [docs/desarrollo/despliegue-frontend.md](docs/desarrollo/despliegue-frontend.md).
- Release a Prod y comprobación post-despliegue: [docs/desarrollo/release.md](docs/desarrollo/release.md) (`uv run python scripts/smoke.py`).
- Sprint Review 1, guion de la demo y vídeo de respaldo: [docs/gestion/sprint-review-1.md](docs/gestion/sprint-review-1.md).
