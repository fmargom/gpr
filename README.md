# InvestigaES — Orientador de grupos y líneas de investigación (v1.0-gpr)

InvestigaES ayuda a estudiantes e investigadores a encontrar **el grupo de investigación universitario que mejor encaja**
con sus intereses y su perfil. Combina búsqueda léxica y semántica, un **recomendador explicable** (cada score se
desglosa por variable), un asistente conversacional, un informe con alternativas y gráficas, comparación de grupos y
universidades, oportunidades (becas y contratos) y un mapa. Cada recomendación enlaza a su **ficha oficial**.

> **Nombre:** el producto se llama **InvestigaES** (antes «GPR»). Los identificadores internos (repositorio `gpr`,
> servicios de Render, proyecto de Supabase, paquetes y variables `GPR_*`) conservan el nombre original.

- **Prod:** <https://gpr-plum.vercel.app> · **Dev:** <https://gpr-git-develop-ordantis-8590s-projects.vercel.app>
- **API:** <https://gpr-api-prod.onrender.com/docs> (OpenAPI) · **Jira:** proyecto SCRUM

## La web

| Ruta | Qué ofrece |
|---|---|
| `/` | Portada: buscador, cifras del catálogo y accesos |
| `/explorar` | Explorador con búsqueda híbrida y filtros |
| `/grupos/[id]` | Ficha del grupo: líneas, investigadores, publicaciones, proyectos relacionados, oportunidades y fuente oficial |
| `/chat` | Asistente: interpreta lo que buscas, recomienda con citas `[n]`, compara y sugiere oportunidades |
| `/informe` | Informe personalizado: alternativas, trade-off, radar, mapa y red de colaboración |
| `/universidades` | Panel por universidad (`/universidades/[code]`) |
| `/comparar` | Comparación lado a lado de grupos o universidades |
| `/mapa` | Mapa de las universidades del catálogo |

## Universidades y fuentes

**10 universidades:** UPV, UV, UC3M, UA, UPM y UGR (portales propios) y La Rioja, Alcalá, León y Burgos (Dialnet
CRIS). Enriquecimiento con **OpenAlex** (publicaciones), **CORDIS** (proyectos europeos) y **AEI + BDNS**
(convocatorias). Scraping respetuoso: `robots.txt`, límite de peticiones y ningún bloqueo eludido; no se guardan
emails ni teléfonos. Fichas de cada fuente en [docs/fuentes/](docs/fuentes/README.md); las bloqueadas (UCLM, UPCT,
EURAXESS) en [limitaciones](docs/limitaciones.md).

## Documentación

| Tema | Documento |
|---|---|
| Arquitectura y decisiones | [docs/arquitectura.md](docs/arquitectura.md) |
| Limitaciones | [docs/limitaciones.md](docs/limitaciones.md) |
| Modelo de datos | [docs/modelo-datos/modelo-datos.md](docs/modelo-datos/modelo-datos.md) |
| Fuentes | [docs/fuentes/](docs/fuentes/README.md) · contrato: [contrato-datos.md](docs/desarrollo/contrato-datos.md) |
| ETL programado | [docs/desarrollo/etl.md](docs/desarrollo/etl.md) |
| API y recomendador | [api-backend.md](docs/desarrollo/api-backend.md) · [recomendador.md](docs/desarrollo/recomendador.md) · [ranking.md](docs/desarrollo/ranking.md) |
| Evaluación | [evaluacion-v1.md](docs/evaluacion/evaluacion-v1.md) · [benchmark](docs/evaluacion/benchmark.md) · [anteriores](docs/evaluacion/) |
| Diseño visual | [DESIGN.md](DESIGN.md) |
| Despliegue y release | [backend](docs/desarrollo/despliegue-backend.md) · [frontend](docs/desarrollo/despliegue-frontend.md) · [release](docs/desarrollo/release.md) · [ramas](docs/desarrollo/ramas.md) |
| Gestión | [riesgos y decisiones](docs/gestion/registro-riesgos-decisiones.md) · [plan final](docs/gestion/plan-final.md) |

## Arquitectura en una línea

Fuentes → `connectors/` → `pipeline/` (ETL en GitHub Actions) → **Supabase** (PostgreSQL + pgvector) → **FastAPI**
en Render (`/search`, `/recommend`, `/chat`, `/report`, `/compare`, `/opportunities`, `/network`, `/universities`)
→ **Next.js** en Vercel. El LLM (Gemini) solo interpreta y redacta; **el orden lo decide siempre el recomendador**,
y sin LLM todo funciona con plantillas. Diagramas en [docs/arquitectura.md](docs/arquitectura.md).

```
backend/app/   API FastAPI (búsqueda, recomendador, chat, informe, comparación, oportunidades, red)
connectors/    un conector por portal + PoliteClient (robots.txt, rate limit)
pipeline/      ETL: scrape → quality → dataset → load → enrich → openalex → cordis → opportunities → affinity
db/            esquema, funciones de búsqueda, RLS y seed (SQL idempotente)
evaluation/    benchmark, métricas (P@k, MRR, NDCG), cobertura, URLs, duplicados, alucinaciones
frontend/      Next.js + TypeScript + Tailwind
tests/         pytest
```

## Ejecutar en local

### Con Docker (recomendado)

```bash
cp .env.example .env              # GEMINI_API_KEY (opcional) y NEXT_PUBLIC_SUPABASE_* para el frontend
SEED=1 docker compose up --build  # Postgres+pgvector, backend y frontend; SEED=1 carga datos sintéticos
# web: http://localhost:3000 · API: http://localhost:8000/docs · Postgres: localhost:55433 (postgres/postgres, BD gpr)
curl -i localhost:8000/ready      # 200 si BD y LLM están listos
docker compose down -v            # parar y borrar el volumen
```

### Sin Docker

Requisitos: [uv](https://docs.astral.sh/uv/), Node 20+ y un PostgreSQL con pgvector (local o Supabase).

```bash
uv sync && cp .env.example .env
export DATABASE_URL=postgresql://postgres:postgres@localhost:55433/gpr
make db-schema                                                 # esquema + búsqueda + RLS (idempotente)
make db-seed                                                   # datos sintéticos, o datos reales con el ETL:
uv run python -m backend.app.embeddings --download fp32        # una vez (corpus); y --download quantized (consultas)
make etl ARGS="--skip openalex cordis"                         # ETL (horas); ver docs/desarrollo/etl.md

uv run uvicorn backend.app.main:app --reload                   # API en :8000
cd frontend && npm ci && npm run dev                           # web en :3000 (frontend/.env.example)
```

Sin `GEMINI_API_KEY` el asistente y el informe responden con plantillas. Con `EMBEDDINGS_ENABLED=false` la búsqueda
funciona solo en modo léxico.

## Tests, calidad y evaluación

```bash
uv run ruff check . && uv run ruff format --check . && uv run pytest -q
TEST_DATABASE_URL=postgresql://postgres:postgres@localhost:55433/gpr_test uv run pytest   # incluye los de BD
cd frontend && npm run lint && npm run build
make eval-all DATABASE_URL=... ARGS="--check-urls --out docs/evaluacion/evaluacion-v1.md"  # evaluación final
```

La CI (GitHub Actions) ejecuta ruff, pytest contra `pgvector/pgvector:pg16`, la imagen Docker y el build del
frontend. Los tests no necesitan el modelo de embeddings ni el LLM.

**Métricas** (benchmark de 8 consultas, dataset inicial de 3 universidades; las de la v1.0 se rellenan en
[evaluacion-v1.md](docs/evaluacion/evaluacion-v1.md)): recomendador del asistente P@5 0,575 · P@10 0,388 ·
MRR 0,938; 40/40 recomendaciones del top-5 con fuente oficial y evidencia; 0 duplicados en el top-5; 0 de 24
respuestas del asistente con entidades no respaldadas. Detalle en
[evaluacion-final-2026-11-16.md](docs/evaluacion/evaluacion-final-2026-11-16.md).

## Despliegue

| Entorno | Rama | Frontend (Vercel) | Backend (Render) |
|---|---|---|---|
| Dev | `develop` | <https://gpr-git-develop-ordantis-8590s-projects.vercel.app> | <https://gpr-api-dev.onrender.com> |
| Prod | `main` | <https://gpr-plum.vercel.app> | <https://gpr-api-prod.onrender.com> |

- Se trabaja en **cofrian/gpr** (`feature/*` → PR a `develop`); Render despliega **fmargom/gpr**, que se
  sincroniza por PR. BD: Supabase, compartida por Dev y Prod (solo cambios aditivos).
- Backend: Blueprint [`render.yaml`](render.yaml) + `backend/Dockerfile` ([guía](docs/desarrollo/despliegue-backend.md)).
- Frontend: Vercel ([guía](docs/desarrollo/despliegue-frontend.md)).
- Datos: ETL programado en [`.github/workflows/etl.yml`](.github/workflows/etl.yml) (secreto `DATABASE_URL`;
  abre una issue `etl-fallo` si falla).
- Release y smoke test (`uv run python scripts/smoke.py [--env dev]`): [release.md](docs/desarrollo/release.md).

## Limitaciones (resumen)

Cobertura de 10 universidades (UCLM, UPCT y EURAXESS bloqueadas); datos desiguales entre fuentes; vínculos CORDIS
inferidos (~73 % de precisión, se muestran como «proyectos relacionados»); recuentos que miden volumen y no calidad;
umbrales sin calibrar con datos de Prod; planes gratuitos (Render duerme, 512 MB); sin cuentas ni perfiles
persistentes. Todo en [docs/limitaciones.md](docs/limitaciones.md).
