# CLAUDE.md — reglas para sesiones de Claude en este repo

Proyecto: orientador de investigación universitaria (FastAPI + Supabase/pgvector + Next.js). Plan vigente: `docs/gestion/plan-final.md`.
Jira: proyecto **SCRUM** en fmargom.atlassian.net. Flujo Gitflow: `feature/*` → `develop` → `main` (release con tag).

**Repos:** se trabaja en el fork **cofrian/gpr** (remoto git `mio`); `origin` = fmargom/gpr (repo de Fernando). Ramas y PRs siempre contra `mio`/`develop` (`gh pr create --repo cofrian/gpr --base develop`). Hacia fmargom/gpr solo se abre un PR por lote cuando el coordinador lo decida.
**Despliegue:** Vercel personal (https://gpr-swart.vercel.app, despliega `develop` del fork). Backend: `gpr-api-dev` en Render (sigue `develop` de fmargom). BD: Supabase `gpr` compartida — cambios solo aditivos.

## Al empezar una sesión
1. Lee `docs/gestion/plan-final.md` y la tarea de Jira asignada (descripción = alcance + **ficheros propios**).
2. Pasa la tarea a **En curso** en Jira y comenta "Empiezo en rama feature/SCRUM-XX-…".
3. Crea un worktree propio desde `develop`:
   `git fetch mio && git worktree add ../gpr-SCRUM-XX -b feature/SCRUM-XX-desc mio/develop`
   Trabaja **solo** dentro de ese worktree (varias sesiones comparten el repo).

## Mientras trabajas
- Toca solo los ficheros propios de la tarea. Si necesitas cambiar algo de otro carril, comenta en la tarea dueña de Jira en vez de editarlo.
- Ficheros compartidos (`pipeline/scrape.py`, `backend/app/main.py`, `frontend/src/components/Header.tsx`, `frontend/src/types/domain.ts`): cambios mínimos (una línea para registrar) y `git rebase mio/develop` antes del PR.
- UI: sigue **estrictamente `DESIGN.md`** y usa los componentes de `frontend/src/components/ui/`. No inventes colores ni tipografías.
- Imágenes: solo con licencia libre y crédito guardado (`image_credit`).
- Commits en español: `SCRUM-XX: qué cambia`. Nunca subas secretos (.env).

## Antes del PR
- Backend: `uv run ruff check . && uv run ruff format --check . && uv run pytest -q`
- Frontend: `cd frontend && npm run lint && npm run build`
- Push a `mio` y PR a `develop` del fork (`--repo cofrian/gpr`) titulado `SCRUM-XX: …`, con qué cambia, cómo probarlo y capturas si hay UI.

## Al terminar
- Comenta en Jira el enlace al PR y pasa la tarea a **En revisión**. Al fusionarse → **Finalizada**.
- Si aparece trabajo nuevo, créalo en Jira (épica correcta, etiquetas `ola-N` y `carril-X`) en vez de ampliar el alcance.
- Borra el worktree: `git worktree remove ../gpr-SCRUM-XX`.

## Datos y Supabase
- Proyecto Supabase **gpr** (`ckojixuixisyacxvugzc`). Toda ingesta pasa por el contrato de `docs/desarrollo/contrato-datos.md` y se carga con `make data-refresh` / `pipeline.load`. Nunca insertes datos a mano ni desde un conector.
- Cambios de esquema: en `db/*.sql` (idempotente) y aplicados con el MCP de Supabase (`apply_migration`) solo tras fusionar el PR.
