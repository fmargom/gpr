# Plan final hacia v1.0-gpr — trabajo en paralelo con varias sesiones de Claude

Fecha: 2026-11-21 · Épicas nuevas: SCRUM-93 (rediseño visual), SCRUM-94 (dashboard de comparación), SCRUM-95 (oportunidades).

Objetivo: cerrar todo lo prometido en `documentacion previa/` y dar un salto visual (UI moderna estilo startup, muy visual, con fotos), con el trabajo repartido en **carriles** que pueden avanzar a la vez sin pisarse.

## 1. Cómo se trabaja (resumen; reglas completas en `CLAUDE.md`)

1. Cada sesión de Claude coge **una tarea de Jira** de su carril y ola, la pasa a **En curso** y se asigna.
2. Trabaja en **su propio git worktree** y rama `feature/SCRUM-XX-descripcion` creada desde `develop`.
3. Solo toca los **ficheros propios** de su tarea (indicados en la descripción de Jira). Si necesita tocar otro carril, lo comenta en la tarea dueña.
4. CI verde en local (`ruff`, `pytest`, `npm run lint && npm run build`) → PR a `develop` con `SCRUM-XX` en el título.
5. Comenta en Jira el enlace al PR y pasa la tarea a **En revisión**; al fusionar, **Finalizada**.

## 2. Olas y dependencias

```
OLA 0 (secuencial, 1-2 sesiones, bloquea al resto)
  SCRUM-97 CLAUDE.md + protocolo        SCRUM-125 cerrar tareas en revisión
  SCRUM-96 DESIGN.md + design system    SCRUM-98 ampliar esquema BD
  SCRUM-99 contratos API (stubs)
        │
        ▼
OLA 1 (en paralelo, hasta 7-8 sesiones)
  fuentes:        SCRUM-100 Dialnet CRIS · 101 UGR · 102 UCLM+UPM · 103 UPCT+UA
  enriquecimiento:SCRUM-104 OpenAlex · 105 CORDIS
  oportunidades:  SCRUM-106 EURAXESS · 107 AEI/BDNS
  ranking:        SCRUM-109 grupos vs institutos · SCRUM-50 pesos
  asistente:      SCRUM-54 follow-up
  backend:        SCRUM-111 /universities /stats /compare
  ops:            SCRUM-112 /ready + logs + docker-compose
  imágenes:       SCRUM-114 banco de imágenes
  ui:             SCRUM-115 landing · 116 chat · 117 explorador y ficha
  dashboard:      SCRUM-119 /universidades · 120 /comparar
        │
        ▼
OLA 2 (integración: necesita datos de la ola 1)
  SCRUM-108 /opportunities · 110 ranking con actividad · 113 ETL programado
  SCRUM-118 informe "wow" · 121 mapa · 122 asistente compara + oportunidades
        │
        ▼
OLA 3 (cierre)
  SCRUM-123 evaluación final · 124 arquitectura y limitaciones · SCRUM-21 release v1.0-gpr
```

## 3. Carriles y ficheros propios (para no pisarse)

| Carril | Tareas | Ficheros propios |
|---|---|---|
| gestion | 97, 125, 21 | CLAUDE.md, docs/gestion/** |
| datos | 98 | db/**, docs/modelo-datos/**, frontend/src/types/supabase.ts |
| fuentes | 100-103 | connectors/<fuente>/**, docs/fuentes/<fuente>.md, tests/fixtures/<fuente>* |
| enriquecimiento | 104, 105 | pipeline/enrich_*.py |
| oportunidades | 106-108 | pipeline/opportunities/**, backend/app/opportunities.py |
| ranking | 109, 110, 50 | backend/app/ranking.py, recommend.py |
| asistente | 54, 122 | backend/app/chat.py, llm.py |
| backend | 99, 111 | backend/app/universities.py, compare.py, db/stats.sql, docs/desarrollo/api-backend.md |
| ops | 112, 113 | backend/app/main.py (middleware), docker-compose.yml, .github/workflows/** |
| imagenes | 114 | frontend/public/img/**, pipeline/images.py |
| ui | 96, 115-118 | DESIGN.md, frontend/src/components/ui/**, globals.css, la página de cada tarea |
| dashboard | 119-121 | frontend/src/app/universidades/**, comparar/**, components/dashboard/**, components/compare/** |
| cierre | 123, 124 | evaluation/**, docs/evaluacion/**, docs/arquitectura.md, docs/limitaciones.md |

**Ficheros compartidos (puntos de conflicto):** `pipeline/scrape.py` (registro de conectores), `backend/app/main.py` (routers), `frontend/src/components/Header.tsx` (navegación), `frontend/src/types/domain.ts`. Regla: cambios de **una línea** (registrar conector o router, añadir enlace) y rebase sobre `develop` justo antes del PR.

## 4. Dirección visual (SCRUM-96 → DESIGN.md)

Usamos **DESIGN.md**, el formato abierto que Google publicó desde Stitch (abril 2026): un markdown en la raíz que describe colores, tipografía, espaciado, componentes y reglas de uso para que cualquier agente genere UI coherente. Todas las sesiones del carril UI/dashboard deben leerlo y seguirlo estrictamente.

Referencias: ElevenLabs, Linear, Vercel, Perplexity.
- Fondo oscuro por defecto con modo claro, un acento de marca con degradado, tipografía Geist/Inter grande y con mucho aire.
- Fotos reales: campus y logos de Wikimedia Commons (con crédito), imágenes por área temática.
- Movimiento con propósito: entradas con *stagger*, gráficas que se dibujan, contadores que suben, transiciones entre páginas (framer-motion). Respetar `prefers-reduced-motion`.
- Componentes: shadcn/ui + Tailwind; gráficas Recharts; mapa MapLibre.
- Accesible (WCAG AA) y responsive desde móvil.

## 5. Arranque recomendado

1. Una sesión hace la ola 0 en orden: 97 → 98 → 99 → 96 (y 125 en paralelo).
2. Al fusionar la ola 0, abrir 6-8 sesiones de la ola 1, una por carril (prioridad: 109, 115, 119/120, 114, 104, 101/100, 116/117, 106).
3. Ola 2 a medida que se fusionan sus dependencias; ola 3 al final, seguida de la release a `main` con tag `v1.0-gpr`.
