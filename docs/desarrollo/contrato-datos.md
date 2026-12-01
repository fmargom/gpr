# Contrato de datos: todo scraping entra igual en Supabase

Proyecto Supabase: **gpr** (`ckojixuixisyacxvugzc`, eu-west-3). Estado a 2026-11-21: UPV 67 estructuras / 1.121 líneas, UV 451 grupos / 1.573 líneas, UC3M 136 grupos / 1.086 líneas, 4.534 investigadores; todo con embeddings.

## Un único camino de entrada

```
conector (connectors/<fuente>/)  ->  GroupRecord validado (connectors/models.py)
  -> data/raw/<fecha>/<UNIV>.jsonl        pipeline.scrape
  -> informe de calidad                    pipeline.quality
  -> data/dataset/<fecha>/*.csv + manifest pipeline.build_dataset (limpieza, idioma, nombres)
  -> Supabase (upsert idempotente, 1 transacción)  pipeline.load
  -> dedupe + embeddings + ODS             make data-enrich
```

Comando único: `DATABASE_URL=... make data-refresh` (o `DATE=2026-11-21 make data-refresh`).

## Reglas (obligatorias para cualquier conector o fuente nueva)

1. **Nunca se escribe en Supabase a mano ni desde el conector.** El conector solo devuelve `GroupRecord`; la carga la hace siempre `pipeline.load`.
2. **El formato es `connectors/models.py`.** Si una fuente trae un campo nuevo, se añade al modelo (y a `COLUMNS` de build_dataset, `STAGING`/`UPSERTS` de load y al esquema en `db/`) en el mismo PR. `extra = "forbid"`: un campo no declarado rompe la validación a propósito.
3. **Universidad nueva** = una fila en `data/universities.csv` (con ROR, ciudad, lat/lon) y un paquete `connectors/<code>/` cuyo `extractor.py` defina una subclase de `Connector` con atributo `code`. Se descubre solo (`connectors.base.registry()`), `pipeline/scrape.py` toma de ahí sus `CODES` y `GroupRecord.university_code` se valida contra el CSV (`known_universities()`): no hay que tocar `connectors/models.py` (SCRUM-126).
4. **Claves naturales** (garantizan que re-scrapear no duplica): universidad = `code`; grupo = (`university`, `external_id`); línea = (`grupo`, `name`); investigador = (`university`, `external_id`) o nombre normalizado.
5. **Nulos**: cadena vacía -> `NULL`; descripción e investigadores pueden faltar, `official_url` y `source_url` nunca.
6. **Trazabilidad**: cada fila lleva `source_url` y `retrieved_at`.
7. **Tipo de entidad**: `group_type` correcto (`group`, `institute`, `department`, `centre`) — lo usa el ranking (SCRUM-109).
8. **Datos que no son grupos** (publicaciones OpenAlex, proyectos CORDIS, oportunidades) siguen el mismo patrón: modelo Pydantic -> CSV versionado -> upsert idempotente por clave natural en `pipeline.load` (o un `pipeline/load_<entidad>.py` hermano).
10. **Vigencia**: `pipeline.load` pone `research_group.active = false` a los grupos que ya no vienen en el dataset de su universidad (solo universidades presentes en el dataset) y actualiza `last_seen_at` de los que sí. Nunca se borran.
11. **Publicaciones OpenAlex** (SCRUM-104): `make data-openalex` = `pipeline.enrich_openalex` (escribe `publications*.csv` en la carpeta del dataset) + `pipeline.load_publications` (upsert por `openalex_id`, procedencia en `source_record`). Variables opcionales `OPENALEX_MAILTO` y `OPENALEX_API_KEY`; nunca un email en el código.
9. Antes del PR de un conector: `pytest` con fixtures HTML de la fuente y una ejecución con `--limit 5` cargada en una BD local.
12. **Personas UPV desde OpenAlex** (SCRUM-149): Explora UPV solo nombra responsables de proyecto. El conector UPV añade, como `member`, los autores OpenAlex (≥3 trabajos) cuya *última afiliación conocida* es la propia unidad, **solo** para las estructuras con institución propia en ROR/OpenAlex: INGENIO, ITQ, I3M, IBMCP y CBM (tabla en `connectors/upv/openalex_people.py`). Clave `external_id = openalex:A…`, `profile_url` = ORCID u OpenAlex, y la pertenencia lleva como `source_url` la consulta OpenAlex. Se omiten los que ya figuran como responsables (`name_compatible`). Los departamentos y demás institutos no existen en ROR/OpenAlex: asignar autores "UPV" a ellos exigiría casar afiliaciones libres o temas, que no es fiable, así que **no se hace**.
