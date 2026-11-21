# GPR — Orientador de grupos y líneas de investigación

GPR ayuda a encontrar el grupo de investigación que mejor encaja con una persona en tres universidades (UPV, UV y
UC3M). Combina búsqueda léxica y semántica, un recomendador explicable que tiene en cuenta el perfil (skills y
ubicación), un asistente conversacional y un informe narrativo con gráficas. Cada recomendación enlaza a su ficha
oficial.

- **Prod:** <https://gpr-plum.vercel.app> · **Dev:** <https://gpr-git-develop-ordantis-8590s-projects.vercel.app>
- **Jira:** proyecto SCRUM · <https://fmargom.atlassian.net/jira/software/projects/SCRUM/boards/1/backlog>

## Arquitectura

```mermaid
flowchart LR
    subgraph Fuentes
        A[UPV eXplora] & B[UV Oferta C-T] & C[UC3M Research Portal]
    end
    subgraph Pipeline["Pipeline de datos (una vez)"]
        D[scrape] --> E[build_dataset] --> F[load] --> G[dedupe] --> H[embed] --> I[sdg]
    end
    A & B & C --> D
    I --> DB[(Supabase: PostgreSQL + pgvector)]
    subgraph Backend["FastAPI en Render"]
        S["/search"] & R["/recommend"] & CH["/chat"] & RP["/report"]
        RK[Recomendador] --- EMB[Embeddings E5 · ONNX]
    end
    DB <--> Backend
    CH & RP <--> LLM[Gemini API]
    FE["Next.js en Vercel"] --> Backend
    FE -->|detalle de grupo| DB
```

| Capa | Tecnología | Dónde |
|---|---|---|
| Datos | PostgreSQL 17 + pgvector en Supabase (una BD compartida por Dev y Prod, D-05) | `db/` |
| Conectores y pipeline | Python: scraping respetuoso, limpieza, carga, duplicados, embeddings y ODS | `connectors/`, `pipeline/` |
| Backend | FastAPI. El ranking lo hace siempre el recomendador; el LLM solo interpreta y redacta (D-06, D-20) | `backend/app/` |
| Embeddings | `intfloat/multilingual-e5-small` con ONNX Runtime, 384 dimensiones (D-22) | `backend/app/embeddings.py` |
| LLM | Gemini API, con degradación a plantillas si falla (D-21) | `backend/app/llm.py` |
| Frontend | Next.js 15 + TypeScript + Tailwind; mapa con Leaflet | `frontend/` |

## Estructura

```
backend/app/        API FastAPI
  search.py           /search: léxica, semántica e híbrida                     SCRUM-79, 45
  ranking.py          recomendador: variables, pesos, perfil y evidencia       SCRUM-46..49
  recommend.py        /recommend                                               SCRUM-59
  chat.py             /chat: perfil, respuesta con fuentes, sin resultados     SCRUM-52, 53, 55, 82
  report.py           /report: informe narrativo y datos de las gráficas       SCRUM-81, 83, 84
  embeddings.py       modelo de embeddings (ONNX)                              SCRUM-43
connectors/         Conectores UPV, UV y UC3M                                  SCRUM-30..34
pipeline/           scrape -> build_dataset -> load -> dedupe -> embed -> sdg  SCRUM-35..40, 39, 44, 92
evaluation/         Benchmark, métricas, test de alucinaciones y evaluación final  SCRUM-75..78, 56
data/               universities.csv, datos crudos y dataset versionado
db/                 Esquema, búsqueda, RLS y seed (SQL idempotente)            SCRUM-28, 41, 42, 45, 58
docs/               Fuentes, modelo de datos, desarrollo, evaluación, calidad y gestión
frontend/           Inicio, explorador, asistente, informe y detalle de grupo
tests/              pytest (parsers, pipeline, API, recomendador, chat, informe)
```

## Modelo de datos

`university` 1—N `research_group` 1—N `research_line`; `researcher` N—M `research_group` (`group_researcher`, con
rol). Cada tabla guarda `source_url` y `retrieved_at`. En la UPV la unidad es la estructura (instituto,
departamento o centro), marcada con `group_type` (D-11). Diagrama y políticas en
[docs/modelo-datos/modelo-datos.md](docs/modelo-datos/modelo-datos.md).

| | UPV | UV | UC3M | Total |
|---|---|---|---|---|
| Grupos o estructuras | 67 | 451 | 136 | 654 |
| Líneas | 1.121 | 1.573 | 1.086 | 3.780 |
| Investigadores | 0 | 2.361 | 2.173 | 4.534 |

## Fuentes

| Universidad | Portal | Análisis |
|---|---|---|
| UPV | eXplora (`aplicat.upv.es/exploraupv`) | [docs/fuentes/upv-explora.md](docs/fuentes/upv-explora.md) |
| UV | Oferta Científico-Tecnológica (`www.uv.es`) | [docs/fuentes/uv-oct.md](docs/fuentes/uv-oct.md) |
| UC3M | Research Portal (`researchportal.uc3m.es`) | [docs/fuentes/uc3m-research-portal.md](docs/fuentes/uc3m-research-portal.md) |

Scraping único (dataset 2026-11-07), respetando `robots.txt` y los límites de cada portal. No se guardan emails ni
teléfonos (D-13).

## Puesta en marcha (local)

Requisitos: [uv](https://docs.astral.sh/uv/), `psql`, Docker (u OrbStack) y Node 20+.

```bash
uv sync                                    # Python 3.11 + dependencias
cp .env.example .env                       # y rellenar

docker run -d --name gpr-pg -e POSTGRES_PASSWORD=postgres -e POSTGRES_DB=gpr -p 55433:5432 pgvector/pgvector:pg16
export DATABASE_URL=postgresql://postgres:postgres@localhost:55433/gpr

make db-schema                             # esquema + búsqueda + RLS (idempotente)
uv run python -m pipeline.load             # dataset real (o `make db-seed` para datos sintéticos)

uv run python -m backend.app.embeddings --download fp32        # una vez, ~450 MB (corpus y ODS)
uv run python -m backend.app.embeddings --download quantized   # una vez, ~125 MB (consultas)
make data-enrich                           # duplicados + embeddings + ODS

uv run uvicorn backend.app.main:app --reload
curl "localhost:8000/search?q=visión%20por%20computador&mode=hybrid"

cd frontend && npm ci && npm run dev       # http://localhost:3000 (variables en frontend/.env.example)
```

## Arranque local con Docker

`docker-compose.yml` levanta Postgres 16 + pgvector (esquema, búsqueda y RLS de `db/` aplicados al crear el volumen), el backend (`backend/Dockerfile`) y el frontend en modo dev (Node 22).

```bash
cp .env.example .env              # GEMINI_API_KEY (opcional) y NEXT_PUBLIC_SUPABASE_* para el frontend
SEED=1 docker compose up --build  # SEED=1: datos sintéticos de db/seed.sql (solo con el volumen vacío)

curl localhost:8000/health        # vivo
curl -i localhost:8000/ready      # 200 si BD y LLM listos; 503 con el detalle si no
# frontend: http://localhost:3000 · Postgres: localhost:55433 (postgres/postgres, BD gpr)

docker compose down -v            # parar y borrar el volumen (vuelve a ejecutar los init)
```

El backend escribe una línea JSON por petición en stdout (`request_id`, `method`, `endpoint`, `status_code`, `duration_ms`, `error_type`; nunca cuerpos ni claves). El nivel se ajusta con `LOG_LEVEL` y la cabecera `X-Request-ID` entrante se reutiliza y se devuelve en la respuesta.

## Pipeline de datos

```bash
uv run python -m pipeline.scrape                              # ~40 min; respeta robots.txt y rate limit
uv run python -m pipeline.build_dataset --date AAAA-MM-DD     # limpieza + idioma -> CSV
uv run python -m pipeline.quality --date AAAA-MM-DD --check-urls 10
DATABASE_URL=... uv run python -m pipeline.load               # idempotente
DATABASE_URL=... make data-enrich                             # dedupe -> embed -> sdg
```

## API

`GET /health` · `GET /search` · `POST /recommend` · `POST /chat` · `POST /report`. Referencia en
[docs/desarrollo/api-backend.md](docs/desarrollo/api-backend.md); recomendador en
[docs/desarrollo/recomendador.md](docs/desarrollo/recomendador.md); contrato del informe en
[docs/desarrollo/informe-contrato.md](docs/desarrollo/informe-contrato.md). OpenAPI en `/docs` de cada entorno.

## Métricas

Benchmark de 8 consultas con juicios de relevancia ([criterio](docs/evaluacion/benchmark.md)), relevancia ≥ 1:

| Sistema | P@5 | P@10 | MRR |
|---|---|---|---|
| Búsqueda léxica (Sprint 1) | 0,375 | 0,237 | 0,766 |
| Búsqueda semántica | 0,500 | 0,350 | 0,906 |
| Asistente del Sprint 1 (conceptos del LLM, solo léxica) | 0,575 | 0,350 | 0,885 |
| **Recomendador del asistente (conceptos + semántica)** | **0,575** | **0,388** | **0,938** |

| Otras medidas | Resultado | Informe |
|---|---|---|
| Recomendaciones del top-5 con fuente oficial y evidencia | 40 de 40 | [evaluación final](docs/evaluacion/evaluacion-final-2026-11-16.md) |
| URLs oficiales del top-5 que responden | 27 de 27 | ídem |
| Grupos duplicados en un top-5 | 0 | ídem |
| Respuestas del asistente con entidades no respaldadas | 0 de 24 | [alucinaciones](docs/evaluacion/alucinaciones-2026-11-15.md) |
| Precisión de la clasificación por ODS (muestra de 50 líneas) | 0,81 | [ODS](docs/evaluacion/ods.md) |

```bash
uv run python -m evaluation.run --system lexical|semantic|hybrid|concepts|recommender
uv run python -m evaluation.final --check-urls
uv run python -m evaluation.hallucination          # usa Gemini
```

Comparativa y análisis de errores: [docs/evaluacion/comparativa-lexica-semantica.md](docs/evaluacion/comparativa-lexica-semantica.md).

## Tests y calidad

```bash
docker exec gpr-pg psql -U postgres -c "CREATE DATABASE gpr_test"   # una vez
TEST_DATABASE_URL=postgresql://postgres:postgres@localhost:55433/gpr_test uv run pytest
uv run ruff check . && uv run ruff format --check .
cd frontend && npm run lint && npm run typecheck && npm run build
```

Sin `TEST_DATABASE_URL`, los tests de base de datos se saltan. La CI (GitHub Actions) los ejecuta siempre contra
`pgvector/pgvector:pg16`, construye la imagen Docker y el frontend. Los tests no necesitan el modelo de embeddings
ni el LLM (usan dobles).

## Despliegue

| Entorno | Rama | Frontend (Vercel) | Backend (Render) |
|---|---|---|---|
| Dev | `develop` | <https://gpr-git-develop-ordantis-8590s-projects.vercel.app> | <https://gpr-api-dev.onrender.com> |
| Prod | `main` | <https://gpr-plum.vercel.app> | <https://gpr-api-prod.onrender.com> |

`feature/*` → PR a `develop` (Dev) → PR a `main` (Prod, al final de cada sprint).

- Ramas: [docs/desarrollo/ramas.md](docs/desarrollo/ramas.md)
- Backend: [docs/desarrollo/despliegue-backend.md](docs/desarrollo/despliegue-backend.md), `render.yaml` y `backend/Dockerfile`
- Frontend: [docs/desarrollo/despliegue-frontend.md](docs/desarrollo/despliegue-frontend.md)
- Release y comprobación (`uv run python scripts/smoke.py [--env dev]`): [docs/desarrollo/release.md](docs/desarrollo/release.md)

## Limitaciones

- **Benchmark pequeño**: 8 consultas, con juicios de una sola persona asistida por Claude Code. Los pesos del
  recomendador se ajustaron con ese mismo benchmark, así que sus cifras son optimistas.
- **Datos desiguales entre fuentes**: la UPV publica estructuras y no investigadores (D-11); la UC3M no publica
  descripciones. El criterio «equipo» del informe no existe para la UPV.
- **Sin proyectos, publicaciones ni oportunidades** (D-09): el trade-off usa solo criterios derivados de líneas,
  investigadores, ubicación y ODS.
- **ODS orientativos**: clasificación automática; el 76 % de las líneas queda sin ODS y la muestra etiquetada está
  pendiente de revisión por el equipo.
- **El mapa sitúa universidades, no grupos**: las fuentes no publican la sede de cada grupo.
- **Scraping único**: los datos son del 2026-11-07 y no se actualizan (D-07).
- **Planes gratuitos**: Render duerme el servicio tras 15 minutos (el primer acceso tarda 30–60 s) y Gemini tiene
  cuota; cuando se agota, el asistente y el informe responden con plantillas.
- **El LLM varía entre ejecuciones**: la misma conversación puede dar conceptos algo distintos y, con ellos,
  afinidades ligeramente diferentes.

Riesgos y decisiones: [docs/gestion/registro-riesgos-decisiones.md](docs/gestion/registro-riesgos-decisiones.md).
Sprint Reviews: [1](docs/gestion/sprint-review-1.md) · [2](docs/gestion/sprint-review-2.md).
