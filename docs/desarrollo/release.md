# Release a Prod (SCRUM-74) — checklist de la v1.0-gpr (SCRUM-21, SCRUM-124)

Checklist para pasar `develop` a `main` y etiquetar la versión. Se usó en `v0.1-sprint1` (PR #5) y `v0.2-chat`
(PR #11); esta versión añade la sincronización entre repositorios, la carga de datos de la v1.0 y la comprobación
de las páginas nuevas.

| Entorno | Frontend (Vercel) | Backend (Render) | Rama |
|---|---|---|---|
| Dev | https://gpr-git-develop-ordantis-8590s-projects.vercel.app | https://gpr-api-dev.onrender.com | `develop` |
| Prod | https://gpr-plum.vercel.app | https://gpr-api-prod.onrender.com | `main` |

Los dos entornos comparten la base de datos de Supabase (D-05). **Render despliega desde `fmargom/gpr`**, mientras
que el trabajo diario se hace en `cofrian/gpr` ([arquitectura](../arquitectura.md#3-despliegue)).

## 0. Sincronizar cofrian/gpr → fmargom/gpr

- [ ] En `cofrian/gpr`, todos los PR de la release están fusionados en `develop` y la CI está en verde.
- [ ] PR de sincronización `cofrian:develop → fmargom:develop`:
      ```bash
      gh pr create -R fmargom/gpr --base develop --head cofrian:develop \
        --title "Sync v1.0-gpr desde cofrian/gpr" --body "Lista de PR y tickets incluidos…"
      ```
- [ ] Merge con **"Create a merge commit"** (sin *squash*) para que las dos historias no diverjan.
- [ ] Render (`gpr-api-dev`) despliega `develop` de fmargom; comprobar que el deploy queda **live**.

## 1. Antes de la release (en Dev)

- [ ] Los cambios de base de datos (`db/*.sql`) son **aditivos e idempotentes** y ya están aplicados en Supabase
      (`make db-schema` con el `DATABASE_URL` de Supabase o `apply_migration` del MCP), porque Dev y Prod
      comparten la BD.
- [ ] **Carga de datos de la v1.0** con el ETL (`docs/desarrollo/etl.md`), antes de desplegar el backend que los usa:
  - [ ] Manual: *Actions → ETL → Run workflow* (todas las etapas), o en local `make etl DATABASE_URL=...`.
  - [ ] El resumen (`etl-summary-<run_id>` o `data/runs/latest.json`) no tiene `critical_failed` y cada conector
        aparece con filas; sin 503 sostenidos de Dialnet CRIS ([limitaciones](../limitaciones.md#dialnet-cris-habilitado-con-condiciones)).
  - [ ] No hay issue abierta con la etiqueta `etl-fallo` (o está explicada).
  - [ ] Comprobación rápida: `make db-check` → hay grupos de las 10 universidades, líneas con embedding,
        publicaciones, proyectos y oportunidades abiertas.
- [ ] Las variables existen en los **dos** servicios de Render (`DATABASE_URL`, `CORS_ORIGINS`, `GEMINI_API_KEY`)
      y en Vercel (Production y Preview); el secreto `DATABASE_URL` existe en GitHub Actions.
- [ ] La comprobación de Dev pasa: `uv run python scripts/smoke.py --env dev`.
- [ ] Prueba manual en Dev de todas las páginas (lista de la sección 3), también en el móvil.
- [ ] Evaluación de la versión: `make eval-all DATABASE_URL=... ARGS="--check-urls --out docs/evaluacion/evaluacion-v1.md"`
      y revisar los números ([plantilla](../evaluacion/evaluacion-v1.md)).

## 2. Release

- [ ] PR `develop → main` en `fmargom/gpr` titulado `Release v1.0-gpr`, con la lista de PR y tickets.
- [ ] Merge con **"Create a merge commit"** (no *squash*). Si alguna vez se hizo *squash*, reconciliar `main` en
      `develop` sin cambios de contenido (como en la release #11).
- [ ] Etiqueta sobre el commit de merge (en el remoto de fmargom/gpr, y la misma en cofrian/gpr):
      ```bash
      git fetch <remoto-fmargom> && git tag -a v1.0-gpr <remoto-fmargom>/main -m "Release v1.0-gpr" \
        && git push <remoto-fmargom> v1.0-gpr && git push <remoto-cofrian> v1.0-gpr
      ```
- [ ] Release de GitHub a partir de la etiqueta, enlazando README, arquitectura, limitaciones y evaluación.

## 3. Despliegue y comprobación en Prod

Render (backend) y Vercel (frontend) despliegan `main` automáticamente; tarda 1–3 min.

- [ ] Render → `gpr-api-prod` → el último deploy está **live** con el commit de la release.
- [ ] Vercel → proyecto `gpr` → el deploy de *Production* está **Ready** con el mismo commit.
- [ ] Comprobación automática: `uv run python scripts/smoke.py`. Revisa `/health` (`db: ok`, `llm: configured`,
      embeddings), `/search`, `/chat` (con fuentes, desglose y evidencia), `/report`, CORS y las páginas
      `/`, `/explorar`, `/chat`, `/informe`, `/universidades`, `/comparar`, `/mapa` y `/grupos/[id]`.
- [ ] API nueva (a mano o con `curl`): `GET /universities`, `GET /universities/{code}/stats`,
      `GET /compare?...`, `GET /opportunities`, `GET /groups/{id}/opportunities`, `GET /network`, `GET /ready`.
- [ ] Prueba end-to-end en https://gpr-plum.vercel.app:
  - [ ] **Inicio** (`/`): carga con imágenes y cifras.
  - [ ] **Explorar** (`/explorar`): resultados, y los filtros los cambian.
  - [ ] **Ficha** (`/grupos/[id]`): líneas, investigadores, publicaciones, «proyectos relacionados»,
        oportunidades y «Fuente oficial ↗».
  - [ ] **Asistente** (`/chat`): una consulta del guion devuelve tarjetas con afinidad, explicación y citas;
        una pregunta de comparación y otra de oportunidades.
  - [ ] **Informe** (`/informe`): alternativas, radar, mapa y red.
  - [ ] **Universidades** (`/universidades` y `/universidades/[code]`): cifras de las 10 universidades.
  - [ ] **Comparar** (`/comparar`): dos o tres grupos/universidades con su conclusión.
  - [ ] **Mapa** (`/mapa`): las 10 universidades.
  - [ ] **Móvil**: la misma ruta a 390 px.
- [ ] Cerrar en Jira los tickets que dependían del despliegue a Prod.

## 4. Calentamiento antes de una demo

El plan gratuito de Render duerme el servicio tras ~15 min sin tráfico, y el primer acceso tarda 30–60 s (R-11).

- [ ] 10 minutos antes: `uv run python scripts/smoke.py` (despierta backend y frontend).
- [ ] Abrir https://gpr-plum.vercel.app en el navegador de la presentación; si pasan más de 10 min, repetir.
- [ ] Tener a mano el vídeo de respaldo de la demo (fuera del repositorio).

## Marcha atrás

- **Frontend**: Vercel → Deployments → el deploy anterior de Production → *Promote to Production* (inmediato).
- **Backend**: Render → `gpr-api-prod` → Deploys → el deploy anterior → *Rollback*.
- **Código**: PR `revert` sobre `main` y volver a desplegar. Los cambios de BD aditivos no hace falta deshacerlos.
- **Datos**: las cargas son idempotentes; un ETL defectuoso se corrige relanzando las etapas afectadas.
- Si falla **solo el LLM** (cuota o saturación de Gemini), no hace falta volver atrás: `/chat` sigue respondiendo
  sin LLM (`mode: "lexical"`, D-21).
