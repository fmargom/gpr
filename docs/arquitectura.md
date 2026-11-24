# Arquitectura de InvestigaES v1.0 (SCRUM-124)

InvestigaES (nombre interno: GPR) es un orientador de grupos y líneas de investigación universitaria. Este documento describe la arquitectura
**tal como está implementada** en la v1.0-gpr y las decisiones que la explican. El detalle de cada decisión está
en el [registro de riesgos y decisiones](gestion/registro-riesgos-decisiones.md); las limitaciones, en
[limitaciones.md](limitaciones.md).

## 1. Componentes y flujo de datos

```mermaid
flowchart LR
    subgraph Fuentes["Fuentes oficiales"]
        U1["Portales de universidades<br/>UPV · UV · UC3M · UA · UPM · UGR"]
        U2["Dialnet CRIS<br/>UNIRIOJA · UAH · ULE · UBU"]
        E1["OpenAlex API<br/>(publicaciones)"]
        E2["CORDIS<br/>(CSV de proyectos UE)"]
        O1["AEI · BDNS<br/>(convocatorias)"]
    end

    subgraph Conectores["connectors/"]
        PC["PoliteClient<br/>robots.txt · rate limit · reintentos"]
        CX["un conector por portal<br/>→ modelos del contrato"]
    end

    subgraph ETL["pipeline/ (pipeline.etl)"]
        S1[scrape] --> S2[quality] --> S3[dataset] --> S4[load] --> S5["enrich<br/>dedupe · embed · sdg"]
        S5 --> S6[openalex] --> S7[cordis] --> S8[opportunities] --> S9[affinity]
    end

    DB[("Supabase<br/>PostgreSQL 17 + pgvector<br/>db/*.sql idempotente")]

    subgraph API["FastAPI (backend/app) en Render"]
        A1["/search"] & A2["/recommend"] & A3["/chat"] & A4["/report"]
        A5["/compare"] & A6["/opportunities"] & A7["/network"] & A8["/universities"]
        RK["Recomendador<br/>(ranking.py)"]
        EMB["Embeddings E5-small<br/>ONNX, 384 dims"]
    end

    LLM["Gemini API<br/>(interpreta y redacta)"]
    FE["Next.js en Vercel<br/>/ · /explorar · /grupos/[id] · /chat<br/>/informe · /universidades · /comparar · /mapa"]
    GHA["GitHub Actions<br/>etl.yml (cron)"]

    U1 & U2 --> PC --> CX --> S1
    E1 --> S6
    E2 --> S7
    O1 --> S8
    S4 & S5 & S6 & S7 & S8 & S9 --> DB
    GHA -. lanza .-> ETL
    DB <--> API
    A2 & A3 & A4 --> RK --> EMB
    A3 & A4 <-. opcional .-> LLM
    FE --> API
    FE -->|lectura pública con RLS| DB
```

**Flujo de una recomendación** (`/chat`, `/recommend`, `/report`):

1. El usuario escribe en la web (Next.js). El frontend llama a la API de Render.
2. `/chat` pide a Gemini que **interprete** el mensaje: conceptos, perfil (formación, skills, ubicación, objetivo)
   e idioma. Sin LLM, se usa el texto tal cual (D-20, D-21).
3. El **recomendador** (`backend/app/ranking.py`) calcula el ranking con variables explícitas: similitud
   semántica (pgvector), coincidencia léxica, encaje de skills y ubicación, y actividad (publicaciones OpenAlex y
   proyectos CORDIS), con pesos fijos y desglose por variable (D-23, D-24).
4. Gemini **redacta** la respuesta sobre los resultados ya ordenados, citando `[n]`; la API valida las citas y
   devuelve las fuentes oficiales (D-25). Sin LLM, la respuesta sale de plantillas.
5. El informe (`/report`) añade alternativas, trade-off, radar, mapa y red de colaboración con los mismos datos.

## 2. Piezas

| Capa | Qué hace | Código | Documentación |
|---|---|---|---|
| Conectores | Un conector por portal, con `PoliteClient` (robots.txt, ≥ 1 s por host, ≥ 5 s en Dialnet, `Retry-After`). Devuelven modelos del contrato de datos | `connectors/` | [fuentes/](fuentes/README.md), [contrato-datos.md](desarrollo/contrato-datos.md) |
| Pipeline / ETL | Etapas `scrape → quality → dataset → load → enrich → openalex → cordis → opportunities → affinity`; cargas idempotentes, resumen JSON por ejecución, bloqueo contra ejecuciones solapadas | `pipeline/` | [etl.md](desarrollo/etl.md) |
| ETL programado | GitHub Actions: completo los lunes, oportunidades a diario; abre una issue `etl-fallo` si falla | `.github/workflows/etl.yml` | [etl.md](desarrollo/etl.md) |
| Base de datos | PostgreSQL + pgvector en Supabase; esquema aditivo en SQL idempotente, funciones de búsqueda y RLS de solo lectura | `db/` | [modelo-datos.md](modelo-datos/modelo-datos.md) |
| API | FastAPI: búsqueda, recomendación, chat, informe, comparación, oportunidades, red y universidades; `/health` y `/ready` | `backend/app/` | [api-backend.md](desarrollo/api-backend.md), [recomendador.md](desarrollo/recomendador.md), [ranking.md](desarrollo/ranking.md) |
| Embeddings | `intfloat/multilingual-e5-small` en ONNX Runtime (fp32 para el corpus, cuantizado para consultas); cabe en 512 MB | `backend/app/embeddings.py` | [modelo-embeddings.md](evaluacion/modelo-embeddings.md) |
| LLM | Gemini (modelo principal + respaldo), timeout y degradación a plantillas | `backend/app/llm.py` | D-19, D-21 |
| Frontend | Next.js + TypeScript + Tailwind, design system propio | `frontend/` | [DESIGN.md](../DESIGN.md), [despliegue-frontend.md](desarrollo/despliegue-frontend.md) |
| Evaluación | Benchmark, P@k, MRR, NDCG, trazabilidad, cobertura, duplicados, alucinaciones | `evaluation/` | [evaluacion-v1.md](evaluacion/evaluacion-v1.md) |

## 3. Despliegue

```mermaid
flowchart LR
    DEV["cofrian/gpr<br/>(trabajo diario: feature/* → develop)"] -- "PR de sincronización" --> UP["fmargom/gpr<br/>(develop → main)"]
    UP -- "develop / main" --> R["Render<br/>gpr-api-dev · gpr-api-prod<br/>(Docker, plan free 512 MB)"]
    UP -- "main" --> V["Vercel<br/>Prod"]
    DEV -- "develop" --> VD["Vercel personal<br/>(preview del fork)"]
    R --> SB[("Supabase<br/>BD compartida Dev/Prod")]
    R --> G["Gemini API"]
    GH["GitHub Actions<br/>CI + ETL"] --> SB
```

- **Repositorios:** el trabajo se hace en **cofrian/gpr** (ramas `feature/*` → PR a `develop`). **Render despliega
  desde fmargom/gpr**, así que los cambios llegan a Dev/Prod mediante un **PR de sincronización cofrian → fmargom**
  ([release.md](desarrollo/release.md)).
- **Backend:** Render, Blueprint `render.yaml`, imagen `backend/Dockerfile` con el modelo de embeddings dentro
  (~240 MB de los 512 MB). `gpr-api-dev` sigue `develop`, `gpr-api-prod` sigue `main`.
- **Frontend:** Vercel (Prod en `main`; previews por rama).
- **Base de datos:** un único proyecto Supabase compartido por Dev y Prod (D-05): solo cambios aditivos (R-12).
- **LLM:** Gemini API con clave en las variables de Render; sin clave, todo funciona en modo plantillas.
- **CI:** `.github/workflows/ci.yml` (ruff, pytest con Postgres + pgvector, imagen Docker, lint y build del
  frontend). **ETL:** `.github/workflows/etl.yml` con el secreto `DATABASE_URL`.
- **Local:** `docker compose up` levanta Postgres + pgvector, backend y frontend (ver [README](../README.md)).

## 4. Decisiones clave

| Decisión | Por qué | Registro |
|---|---|---|
| **El LLM no rankea**; el orden lo da siempre el recomendador | Explicabilidad (cada score se desglosa por variable), reproducibilidad (mismo input → mismo orden), control de alucinaciones (el LLM solo puede citar grupos que el recomendador devolvió, y las citas se validan) y evaluación con un benchmark fijo. El LLM interpreta la consulta y redacta | D-06, D-20, D-25 |
| **Gemini por API + modo sin LLM; Ollama opcional para desarrollo local** | El backend vive en Render free (512 MB, sin GPU): un LLM local no cabe en producción, así que Dev/Prod usan Gemini (plan gratuito). El código depende de una interfaz `LLMProvider` (`backend/app/llm.py`) con `GeminiProvider` y `OllamaProvider`, elegida con `LLM_PROVIDER=gemini|ollama|none` (por defecto gemini si hay `GEMINI_API_KEY`, si no none). Ollama sirve para desarrollar sin clave ni cuota (`docker compose --profile ollama up`). Con cualquier proveedor, si falla, `/chat` y `/report` degradan a búsqueda + plantillas (`mode: "lexical"`) | D-19, D-21, R-16, SCRUM-129 |
| **Sin Alembic ni SQLAlchemy**: SQL idempotente en `db/` + `psycopg` | Esquema pequeño y BD compartida Dev/Prod: un único `create_schema.sql` con `CREATE … IF NOT EXISTS` / `ADD COLUMN IF NOT EXISTS` se puede reaplicar sin estado de migraciones; las consultas de búsqueda son funciones SQL (pgvector, `unaccent`) que un ORM no aportaría; menos dependencias y menos memoria en Render | D-08, R-12 |
| PostgreSQL + pgvector en una sola BD | Datos, búsqueda léxica y vectorial en el mismo sitio, sin sincronizar un índice externo | D-01 |
| Embeddings multilingües pequeños en ONNX | Contenido en CA/ES/EN; el modelo debe caber en Render free | D-12, D-22 |
| Puntuación semántica 0,7 × mejor línea + 0,3 × grupo; recomendador por suma ponderada | Un grupo grande no gana solo por tamaño; pesos legibles y calibrados con el benchmark | D-23, D-24 |
| Marcar duplicados (`duplicate_of`, `quality_flags`) en lugar de borrar | BD compartida: cambios reversibles | D-28 |
| Trazabilidad con `source_url` + `retrieved_at` en cada tabla | Toda recomendación enlaza a su ficha oficial | D-10 |
| No guardar emails ni teléfonos | RGPD: minimización | D-13 |
| ETL programado en GitHub Actions (antes: scraping único) | Refresco semanal sin servidor propio; oportunidades a diario. Sustituye a la decisión inicial de scraping único (D-07) | SCRUM-113 |
| No eludir bloqueos (WAF, retos JS, robots.txt) | Política de scraping educado: las fuentes bloqueadas se documentan y se dejan fuera | R-03, [limitaciones.md](limitaciones.md) |
| Una coordenada por universidad en el mapa | Las fuentes no publican la sede de cada grupo | D-31 |
