# ETL programado (SCRUM-113)

Un único punto de entrada, `pipeline/etl.py`, orquesta todo el refresco de datos. Cada etapa reutiliza los
módulos existentes (los mismos que `make data-refresh`, `data-enrich`, `data-openalex`, `data-cordis` y
`data-opportunities`) ejecutándolos en un subproceso.

| # | Etapa | Qué hace | Crítica | BD |
|---|-------|----------|---------|----|
| 1 | `scrape` | `pipeline.scrape` una vez por conector habilitado (si cae una fuente, se sigue) | no | no |
| 2 | `quality` | `pipeline.quality` | no | no |
| 3 | `dataset` | `pipeline.build_dataset` | **sí** | no |
| 4 | `load` | `pipeline.load` (upsert idempotente) | **sí** | sí |
| 5 | `enrich` | `dedupe --apply`, `embed`, `sdg --apply` | **sí** | sí |
| 6 | `openalex` | `enrich_openalex` + `load_publications` | no | sí |
| 7 | `cordis` | `enrich_cordis` + `cordis_load` | no | sí |
| 8 | `opportunities` | AEI, BDNS (independientes) + `opportunities.load` | no | sí |
| 9 | `affinity` | `pipeline.affinity` si existe; hoy la afinidad se calcula al vuelo y la etapa queda `skipped` | no | sí |

Comportamiento:

- **Fallos:** una etapa que falla se registra y se continúa con la siguiente. En `scrape` y `opportunities`
  cada fuente es independiente (estado `partial` si falla alguna).
- **Código de salida:** `0` salvo que falle una etapa crítica (`1`); `2` si ya hay otro ETL en marcha.
- **Bloqueo:** `data/runs/etl.lock` (se crea de forma atómica y se borra al acabar; si tiene más de 6 h se
  considera huérfano). En CI además hay `concurrency: etl`.
- **Resumen:** `data/runs/<timestamp>.json` y `data/runs/latest.json` (gitignored): conectores habilitados y
  excluidos, estado, duración, nº de comandos y errores (últimas líneas de salida) por etapa, recuentos y
  etapas críticas fallidas. La URL de la base de datos nunca aparece en el resumen.
- Sin `DATABASE_URL` las etapas que la necesitan quedan `skipped` (útil para probar scrape/calidad/dataset).

## Fuentes y conectores

- Se ejecutan los conectores descubiertos en `connectors/` (SCRUM-126) salvo:
  - los **bloqueados** según `docs/fuentes` (`BLOCKED` en `pipeline/etl.py`: UCLM, UPCT, EURAXESS). Dialnet CRIS (UNIRIOJA, UAH, ULE, UBU) está habilitado por decisión del equipo (SCRUM-100);
  - los que declaren `enabled = False` en su clase (mecanismo previsto para Dialnet CRIS mientras no se
    resuelvan sus condiciones de uso);
  - los listados en `ETL_DISABLED_CONNECTORS` (p. ej. `UGR,UPM`) o en `--disable`.
- `uv run python -m pipeline.etl --list` muestra etapas y conectores con el motivo de cada exclusión.

## En local

```bash
make etl                                   # todo, con DATABASE_URL de .env
make etl ARGS="--only opportunities"       # solo oportunidades
make etl ARGS="--skip scrape openalex"     # reutiliza data/raw/<DATE> ya descargado
make etl DATE=2026-11-17 ARGS="--only load enrich"
ETL_DISABLED_CONNECTORS=UGR make etl
```

Requisitos: `uv sync`, el modelo de embeddings descargado
(`uv run python -m backend.app.embeddings --download fp32`) y `DATABASE_URL`.

## En CI (`.github/workflows/etl.yml`)

- **Lunes 03:00 UTC:** ETL completo. **Diario 05:00 UTC:** solo `opportunities`.
- **Manual:** *Actions > ETL > Run workflow*, con campos opcionales `only` y `skip`.
- **Hay que añadir el secreto `DATABASE_URL`** (Settings > Secrets and variables > Actions) con la cadena del
  pooler de Supabase. Sin él el job falla en el primer paso. Variable opcional `ETL_DISABLED_CONNECTORS`.
- El modelo de embeddings (`models/`) se cachea con `actions/cache`; solo se descarga si no está en caché.
- El resumen se sube como artifact `etl-summary-<run_id>` (30 días).
- **Alerta de fallo (REFRESH-12, SCRUM-113):** si el job falla (cualquier paso: falta el secreto, falla la
  instalación o el ETL sale con código ≠ 0 por una etapa crítica), el último paso abre una issue en el repositorio
  con la etiqueta `etl-fallo`, el enlace al run, las etapas y el JSON del resumen (primeros 6 KB). Si ya hay una
  issue abierta con esa etiqueta, **comenta en ella** en vez de abrir otra, así que una racha de fallos queda en un
  solo hilo. Usa `gh` con el `GITHUB_TOKEN` del run (el workflow declara `permissions: issues: write`; la etiqueta
  se crea sola la primera vez). Cuando se arregle, **cierra la issue** a mano: el siguiente fallo abrirá una nueva.
  Un `scrape: partial` (una fuente caída) no hace fallar el job y, por tanto, no abre issue: se ve en el resumen.

## Tiempos esperados (orientativos)

| Etapa | Tiempo |
|-------|--------|
| scrape (6 conectores, 1 s entre peticiones) | 30–90 min |
| quality + dataset | < 1 min |
| load | 1–3 min |
| enrich (solo filas nuevas o cambiadas) | 2–10 min; ~30 min la primera vez |
| openalex | 20–60 min |
| cordis (descarga de zips + vinculación) | 5–15 min |
| opportunities | 1–3 min |

Un ETL completo en CI tarda ~1,5–3 h (límite del job: 5 h).

## Si falla

1. Descarga el artifact (o abre `data/runs/latest.json`) y mira `critical_failed` y los `errors` de cada etapa.
2. **Una fuente de scrape cae** (`scrape: partial`): el resto se cargó. Revisa si cambió el HTML o hay
   bloqueo; si es persistente, deshabilítala con `ETL_DISABLED_CONNECTORS` y abre incidencia. No se
   esquivan bloqueos (robots/WAF).
3. **Falla `dataset`/`load`/`enrich`** (exit 1): suele ser contrato de datos (`docs/desarrollo/contrato-datos.md`),
   conexión a Supabase o el modelo no descargado. Corrige y relanza solo lo necesario:
   `make etl ARGS="--only load enrich"` (todas las cargas son idempotentes).
4. **Exit 2 / "Ya hay un ETL en marcha":** espera; si no hay ninguno, borra `data/runs/etl.lock`.
5. **Oportunidades** fallidas se reintentan solas al día siguiente.
