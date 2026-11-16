# Release a Prod al final del sprint (SCRUM-74)

Checklist para pasar `develop` a `main` al cierre de cada sprint. Se usó en la release del Sprint 1
(PR #5 `v0.1-sprint1` y PR #11 `v0.2-chat`) y antes de la primera Sprint Review.

| Entorno | Frontend (Vercel) | Backend (Render) | Rama |
|---|---|---|---|
| Dev | https://gpr-git-develop-ordantis-8590s-projects.vercel.app | https://gpr-api-dev.onrender.com | `develop` |
| Prod | https://gpr-plum.vercel.app | https://gpr-api-prod.onrender.com | `main` |

Los dos entornos comparten la base de datos de Supabase (D-05).

## 1. Antes de la release (en Dev)

- [ ] Todos los PR del sprint están en `develop` y la CI de `develop` está en verde.
- [ ] Los cambios de base de datos (`db/*.sql`) son **aditivos e idempotentes** y ya están aplicados en Supabase
      (`make db-schema` con el `DATABASE_URL` de Supabase), porque Dev y Prod comparten la BD.
- [ ] Si el sprint añade datos derivados (Sprint 2: duplicados, embeddings y ODS), están calculados en Supabase:
      `make data-enrich` con el `DATABASE_URL` de Supabase, **antes** de desplegar el backend que los usa.
      Comprobación: `select count(embedding), count(*) from research_line` → 3779 de 3780.
- [ ] Las variables nuevas existen en los **dos** servicios de Render y en Vercel (Production y Preview),
      p. ej. `GEMINI_API_KEY` en el Sprint 1.
- [ ] La comprobación de Dev pasa: `uv run python scripts/smoke.py --env dev`.
- [ ] Prueba manual en Dev: inicio → explorador (con un filtro) → asistente → detalle → volver, y en el móvil.

## 2. Release

- [ ] PR `develop → main` titulado `Release vX.Y-<nombre>`, con la lista de PR y tickets del sprint.
- [ ] Merge con **"Create a merge commit"** (no *squash*): así `main` y `develop` comparten la historia y la
      siguiente release no arrastra diferencias. Si alguna vez se hizo *squash*, reconciliar `main` en `develop`
      sin cambios de contenido (como en la release #11).
- [ ] Etiqueta de versión sobre el commit de merge:
      ```bash
      git fetch && git tag -a vX.Y-<nombre> origin/main -m "Release vX.Y: <resumen>" && git push origin vX.Y-<nombre>
      ```

## 3. Despliegue y comprobación en Prod

Render (backend) y Vercel (frontend) despliegan `main` automáticamente; tarda 1–3 min.

- [ ] Render → `gpr-api-prod` → el último deploy está **live** con el commit de la release.
      Si falla la build, revisar los logs del deploy (en el Sprint 1 falló porque `main` aún no tenía el `Dockerfile`).
- [ ] Vercel → proyecto `gpr` → el deploy de *Production* está **Ready** con el mismo commit.
- [ ] Comprobación automática: `uv run python scripts/smoke.py`. Revisa:
  - `/health` (con `db: ok` y `llm: configured`);
  - `/search`;
  - `/chat` (`mode: llm`, con tarjetas y fuente oficial);
  - CORS desde el frontend;
  - las páginas de inicio, explorador, asistente y detalle.
- [ ] Prueba end-to-end en https://gpr-plum.vercel.app:
  - [ ] **Chat**: una consulta del guion de la demo devuelve tarjetas con afinidad y explicación.
  - [ ] **Búsqueda**: el explorador encuentra resultados y los filtros los cambian.
  - [ ] **Fuentes**: «Fuente oficial ↗» abre la ficha de la universidad.
  - [ ] **Móvil**: la misma ruta en el móvil (o DevTools a 390 px).
- [ ] Cerrar en Jira los tickets que dependían del despliegue a Prod.

## 4. Calentamiento antes de una demo

El plan gratuito de Render duerme el servicio tras ~15 min sin tráfico, y el primer acceso tarda 30–60 s (R-11).

- [ ] 10 minutos antes: `uv run python scripts/smoke.py`. Despierta el backend y el frontend y deja hecha una
      consulta al asistente.
- [ ] Abrir https://gpr-plum.vercel.app en el navegador de la presentación; si pasan más de 10 min, repetir.
- [ ] Tener a mano el vídeo de respaldo de la demo (fuera del repositorio).

## Marcha atrás

- **Frontend**: Vercel → Deployments → el deploy anterior de Production → *Promote to Production* (inmediato).
- **Backend**: Render → `gpr-api-prod` → Deploys → el deploy anterior → *Rollback*.
- **Código**: PR `revert` sobre `main` y volver a desplegar. Los cambios de BD aditivos no hace falta deshacerlos.
- Si falla **solo el LLM** (cuota o saturación de Gemini), no hace falta volver atrás: `/chat` sigue respondiendo
  sin LLM (`mode: "lexical"`, D-21).
