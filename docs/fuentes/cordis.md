# CORDIS — proyectos europeos (SCRUM-105)

Proyectos de **Horizon Europe** (2021-2027) y **Horizon 2020** (2014-2020) en los que participan las
universidades del catálogo (`data/universities.csv`), vinculados a sus grupos de investigación.

## Fuente

Datasets abiertos oficiales de CORDIS (también publicados en data.europa.eu). **No se hace scraping HTML.**

| Programa | Fichero |
|---|---|
| Horizon Europe | https://cordis.europa.eu/data/cordis-HORIZONprojects-csv.zip |
| H2020 | https://cordis.europa.eu/data/cordis-h2020projects-csv.zip |

Cada zip (~40-55 MB) trae `project.csv` y `organization.csv`: separador `;`, comillas dobles, UTF-8,
decimales con coma. Se guardan en `data/cache/cordis/` (no versionado). Licencia: reutilización libre con
cita de la fuente (Decisión 2011/833/UE).

## Uso

```bash
make data-cordis DATABASE_URL=postgresql://...            # todo: descarga, CSV y carga
uv run python -m pipeline.enrich_cordis --no-link         # solo proyectos, sin modelo de embeddings
uv run python -m pipeline.enrich_cordis --universities UPV --threshold 0.04 --out-dir /tmp/cordis
```

La vinculación con grupos usa el modelo de la búsqueda (`python -m backend.app.embeddings --download quantized`).

## Flujo (contrato de datos, regla 8)

1. `pipeline/cordis_source.py` — descarga y lee los CSV; modelos Pydantic `ProjectRecord` y `Participation`.
2. **Filtro de universidades** en `organization.csv`:
   - por **PIC** (`organisationID`), tabla `PICS` comprobada a mano (UPV 999864846, UV 999953019,
     UC3M 999899572, UA 999895886, UPM 999974844, UGR 999882015);
   - si el PIC no está en la tabla, por **nombre normalizado exacto** (sin tildes ni mayúsculas) igual al de
     `data/universities.csv`. Sin coincidencias aproximadas: «Fundación Universidad Católica de Valencia» o
     «Fundación … Hospital La Fe» no entran. CORDIS no publica ROR.
3. `pipeline/cordis_link.py` — vínculo proyecto → grupo (ver abajo).
4. `pipeline/enrich_cordis.py` escribe en `data/dataset/<fecha>/`:
   `projects.csv` (clave `source`+`external_id`), `projects_universities.csv` (rol de la universidad),
   `projects_groups.csv` (vínculos aceptados con su `score`), `projects_candidates.csv` (top-3 por
   participación, para auditar el umbral) y `projects_manifest.json`.
5. `pipeline/cordis_load.py` — upsert idempotente en `project` (`ON CONFLICT (source, external_id)`),
   `group_project` (`(group_id, project_id)`) y `source_record` (`entity_type='project'`, `source_name='cordis'`).
   Si cambia el título u objetivo, se anula `project.embedding` para recalcularlo.

Campos: `description` = `objective`; `programme` = `HORIZON` | `H2020`; `budget_eur` = `totalCost`;
`url` = `source_url` = `https://cordis.europa.eu/project/id/<id>`.

## Criterio de vinculación con grupos

CORDIS solo identifica a la **organización**; no publica investigadores ni grupos (el único contacto es un
formulario). Por eso no se puede casar por investigador/coordinador y se usa **similitud semántica**:

- Texto del proyecto: `título. objetivo`. Texto del grupo: el de la búsqueda (`pipeline.embed.group_text`:
  nombre, sigla, área, descripción y nombres de las líneas).
- Modelo `multilingual-e5-small` (el de la búsqueda), coseno entre ambos.
- Solo se comparan grupos **de la universidad participante**.
- **Corrección de hubness**: a cada coseno se le resta el coseno medio de ese grupo con todos los proyectos de
  su universidad (`score`). Sin ella, unos pocos grupos de texto genérico (p. ej. GOTL en UC3M) se llevaban
  proyectos de cualquier tema.
- Se vincula **un único grupo** si `coseno ≥ 0,82`, `score ≥ 0,03` y le saca `≥ 0,005` al segundo; si no,
  el proyecto queda sin grupo (sigue en `project`).
- `group_project.role = 'unknown'`: el rol de CORDIS (coordinador/participante) es de la universidad, no del
  grupo; se conserva en `projects_universities.csv`.

**Precisión estimada: ~73 %** (revisión manual de 30 vínculos aceptados al azar, 22 correctos o plausibles).
Los errores típicos son grupos de área cercana pero no la del proyecto (p. ej. un proyecto de 6G asignado a
un grupo de IA) y unidades grandes (departamentos/institutos de la UPV) cuyo texto es solo el nombre.
**Cobertura**: 248 de 904 participaciones con grupos cargados (~27 %). Los vínculos deben mostrarse como
«proyectos relacionados», no como participación confirmada del grupo. Subir `--threshold` a 0,05 deja
~200 → ~100 vínculos con mejor precisión.

## Resultados (dataset 2026-11-07, CORDIS de 05/11/2026)

| Universidad | Proyectos | Coordinados | HORIZON | H2020 | Vinculados a grupo |
|---|---:|---:|---:|---:|---:|
| UPM | 486 | 99 | 215 | 271 | — (sin grupos en el dataset) |
| UPV | 409 | 94 | 211 | 198 | 74 |
| UGR | 286 | 117 | 160 | 126 | — |
| UC3M | 260 | 85 | 125 | 135 | 109 |
| UV | 235 | 85 | 123 | 112 | 65 |
| UA | 95 | 20 | 46 | 49 | — |

1.677 proyectos distintos. Cuando el dataset traiga grupos de UPM, UGR y UA, basta con volver a ejecutar
`make data-cordis`.

## Limitaciones

- Sin datos de personas en CORDIS: la vinculación es inferida (ver precisión).
- Los PIC se revisaron a mano; si se añade una universidad nueva, se busca su PIC en `organization.csv`
  y se añade a `PICS` (mientras tanto, entra por nombre exacto si coincide).
- Proyectos FP7 y anteriores no se incluyen (fuera de alcance).
