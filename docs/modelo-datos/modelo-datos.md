# Modelo de datos MVP (SCRUM-26, SCRUM-27)

Implementación: [`db/create_schema.sql`](../../db/create_schema.sql) · Datos de prueba: [`db/seed.sql`](../../db/seed.sql)

## Alcance

**Dentro del MVP:** `University`, `ResearchGroup`, `ResearchLine`, `Researcher` y la relación `GroupResearcher`.
**Fuera del MVP:** Project, Publication, Capability, Opportunity y OrganizationalUnit. El departamento o instituto se guarda solo como texto en `research_group.parent_unit`.

**SourceRecord:** no se crea como entidad. Cada tabla lleva `source_url` + `retrieved_at` (decisión D-10). El dataset crudo versionado (SCRUM-35) es el registro de procedencia completo.

## Diagrama ER

```mermaid
erDiagram
    UNIVERSITY ||--o{ RESEARCH_GROUP : "tiene"
    UNIVERSITY ||--o{ RESEARCHER : "emplea"
    RESEARCH_GROUP ||--o{ RESEARCH_LINE : "trabaja en"
    RESEARCH_GROUP ||--o{ GROUP_RESEARCHER : ""
    RESEARCHER ||--o{ GROUP_RESEARCHER : ""

    UNIVERSITY {
        bigint id PK
        text code UK "UPV, UV, UC3M"
        text name
        text short_name
        text city "filtro SCRUM-42"
        text region
        text ror_id UK "nullable, SCRUM-37"
        text website
        text source_url
        timestamptz retrieved_at
    }
    RESEARCH_GROUP {
        bigint id PK
        bigint university_id FK
        text external_id "UK con university_id"
        text name
        text acronym
        text group_type "group|institute|department|centre|other"
        text description "nullable"
        text area
        text parent_unit
        text website
        text language "es|ca|en"
        text official_url
        text source_url
        timestamptz retrieved_at
        vector embedding "384 dims"
        tsvector search_tsv "generada"
    }
    RESEARCH_LINE {
        bigint id PK
        bigint group_id FK
        text external_id "nullable"
        text name "UK con group_id"
        text description "nullable"
        text category
        text language
        text source_url
        timestamptz retrieved_at
        vector embedding "384 dims"
        tsvector search_tsv "generada"
    }
    RESEARCHER {
        bigint id PK
        bigint university_id FK
        text external_id "nullable"
        text full_name
        text normalized_name
        text orcid UK "nullable"
        text position
        text profile_url
        text source_url
        timestamptz retrieved_at
    }
    GROUP_RESEARCHER {
        bigint group_id PK,FK
        bigint researcher_id PK,FK
        text role "director|member|collaborator|unknown"
        text source_url
        timestamptz retrieved_at
    }
```

## Claves, relaciones y cardinalidades

| Relación | Cardinalidad | Implementación | Borrado |
|---|---|---|---|
| University → ResearchGroup | 1 : N | `research_group.university_id` NOT NULL | CASCADE |
| University → Researcher | 1 : N | `researcher.university_id` NOT NULL | CASCADE |
| ResearchGroup → ResearchLine | 1 : N (un grupo puede tener 0 líneas) | `research_line.group_id` NOT NULL | CASCADE |
| ResearchGroup → Capability | 1 : N (0 si la fuente no las publica) | `capability.group_id` NOT NULL | CASCADE |
| ResearchGroup ↔ Researcher | **N : M** con rol | tabla `group_researcher` | CASCADE en ambos lados |

**Claves naturales (para cargas idempotentes con UPSERT):**

| Tabla | Clave natural |
|---|---|
| university | `code` |
| research_group | `(university_id, external_id)` |
| research_line | `(group_id, name)`. La mayoría de fuentes no dan id de línea |
| capability | `(group_id, name)` (SCRUM-128) |
| researcher | `(university_id, external_id)` si la fuente da id; si no, `(university_id, normalized_name)` (índices únicos parciales) |
| group_researcher | `(group_id, researcher_id)` |

**Cómo se calcula `external_id` en cada fuente:** UPV, el código de estructura (`PRHLT`); UV, el `id` de la ficha (`1286263401233`); UC3M, `uc3m-` + el id de la ficha oficial en uc3m.es (`uc3m-1418666185270`). No se usa el id VIVO: alguna ficha enlaza un grupo VIVO equivocado (ver D-16).

### Validación contra las 3 fuentes

| Entidad / campo | UPV | UV | UC3M |
|---|---|---|---|
| research_group.name | estructura | ✅ | ✅ |
| research_group.group_type | institute/department/centre | group | group |
| research_group.description | NULL | ✅ | NULL |
| research_line.name / description | ✅ / ✅ | ✅ / ✅ | ✅ / NULL |
| research_line.category | ámbito | NULL | NULL |
| researcher + group_researcher | sin datos (solo recuento) | ✅ director / collaborator | ✅ director / member |
| official_url | ✅ | ✅ | ✅ |

## Investigadores en varios grupos (SCRUM-27)

- Relación **N:M** mediante `group_researcher(group_id, researcher_id, role)`, con PK compuesta. Un investigador aparece **una sola vez** en `researcher` y tantas veces como grupos tenga en `group_researcher`.
- **Rol:** `director` (responsable o IP del grupo), `member` (miembro), `collaborator` (colaborador o externo) y `unknown` (la fuente no lo indica).
  - Mapeo: UV "Direcció" → director, "Col·laboradors/es" → collaborator; UC3M "Director" → director, resto → member.
- **Identidad de la persona** *dentro de una universidad*:
  1. Si la fuente da un id (`inv50475` en UC3M), se usa `external_id`.
  2. Si no, se usa `normalized_name` = nombre en minúsculas y sin acentos, en formato "apellidos, nombre".
  3. Entre universidades **no** se intenta deduplicar en el MVP. Si en el futuro hay ORCID, `orcid` es único global.
- El seed incluye 4 investigadores en 2 grupos cada uno para probarlo (`SEED-R-02`, `-05`, `-08`, `-12`).

Consulta típica:

```sql
SELECT g.name, gr.role
FROM group_researcher gr JOIN research_group g ON g.id = gr.group_id
WHERE gr.researcher_id = $1;
```

## Política de nulos (SCRUM-27)

Regla general: **solo es obligatorio lo que tienen todas las fuentes y hace falta para la trazabilidad.** El resto admite NULL, y **NULL significa "la fuente no lo publica"**, nunca cadena vacía. Los parsers convierten `''` y espacios en NULL.

| Tabla.campo | ¿Nulo? | Motivo / fuentes sin el dato |
|---|---|---|
| university.code, name, city, source_url | NO | Se definen a mano |
| university.ror_id | SÍ | Se asigna en SCRUM-37 |
| university.short_name, region, website | SÍ | Informativos |
| research_group.name, official_url, source_url, external_id | NO | Imprescindibles para mostrar y para la trazabilidad |
| research_group.group_type | NO (default `group`) | |
| research_group.description | **SÍ** | UPV y UC3M no la publican. La búsqueda usa nombre + líneas |
| research_group.acronym, area, parent_unit, website | SÍ | Varía según la fuente |
| research_group.language | SÍ | Desconocido hasta detectarlo (SCRUM-38) |
| research_group.embedding | SÍ | Se calcula después de la carga |
| research_line.name, source_url | NO | |
| research_line.description | **SÍ** | UC3M solo da el título |
| research_line.external_id, category, language, embedding | SÍ | |
| researcher.full_name, normalized_name, source_url | NO | |
| researcher.external_id, orcid, position, profile_url | SÍ | Varía según la fuente |
| group_researcher.role | NO (default `member`; `unknown` si la fuente no lo dice) | |
| *(cualquier email o teléfono)* | **No se almacena** | Privacidad (D-13) |

Un grupo **sin investigadores** (caso UPV) es válido: la relación es opcional en ese lado. Un grupo **sin líneas** también es válido, pero se señala en el informe de calidad (SCRUM-40).

## Búsqueda

- **Léxica:** columna generada `search_tsv` con pesos (A = nombre o acrónimo, B = descripción, C = área o categoría), configuración `simple` (contenido multilingüe) y `unaccent`, más índice GIN.
- **Semántica:** `embedding vector(384)` en grupos y líneas, con índice HNSW de coseno. La dimensión 384 corresponde a un modelo multilingüe pequeño (p.ej. `paraphrase-multilingual-MiniLM-L12-v2` o `multilingual-e5-small`). **Es provisional** (D-12): si se elige otro modelo, hay que cambiar `vector(384)` y recrear los índices.

## Columnas añadidas en el Sprint 2

Todas con `ADD COLUMN IF NOT EXISTS` en `db/create_schema.sql` (cambios aditivos: la BD es compartida, R-12).

| Tabla | Columna | Tipo | Para qué | Ticket |
|---|---|---|---|---|
| `university` | `latitude`, `longitude` | `double precision` | Campus principal, para el mapa del informe | SCRUM-89 |
| `research_group`, `research_line` | `embedding_model`, `embedding_text_md5` | `text` | Con qué modelo y sobre qué texto se calculó el embedding; evita recalcularlo | SCRUM-44 |
| `research_group` | `duplicate_of` | `bigint` FK | Grupo que se conserva si este es un duplicado | SCRUM-39 |
| `researcher` | `duplicate_of` | `bigint` FK | Investigador que se conserva | SCRUM-39 |
| `research_line` | `quality_flags` | `text[]` | `empty`, `placeholder_description`, `repeated_description` | SCRUM-39 |
| `research_line` | `sdg`, `sdg_scores` | `smallint[]`, `real[]` | ODS de la línea (1–17) y su puntuación, en el mismo orden; vacío = sin ODS claro | SCRUM-92 |

`embedding vector(384)` se rellena con `pipeline.embed` (modelo `multilingual-e5-small`, D-22). Las columnas nuevas
de `research_line` y `research_group.duplicate_of` son legibles por la Data API; `embedding` sigue oculta.

Funciones nuevas en `db/search.sql`: `search_semantic_groups`, `gpr_semantic_scores` y `gpr_semantic_lines`
(SCRUM-45). `search_lexical` y `search_concepts` no cambian.

## Sprint 3: vigencia, proyectos, publicaciones y oportunidades (SCRUM-126, SCRUM-98)

Todo aditivo en `db/create_schema.sql` (`CREATE TABLE IF NOT EXISTS` / `ADD COLUMN IF NOT EXISTS`). RLS de solo
lectura pública en todas las tablas nuevas (`db/rls.sql`); `embedding` de `project` y `opportunity` queda oculto.

```mermaid
erDiagram
    RESEARCH_GROUP ||--o{ GROUP_PROJECT : ""
    PROJECT ||--o{ GROUP_PROJECT : ""
    RESEARCH_GROUP ||--o{ GROUP_PUBLICATION : ""
    PUBLICATION ||--o{ GROUP_PUBLICATION : ""
    RESEARCHER ||--o{ RESEARCHER_PUBLICATION : ""
    PUBLICATION ||--o{ RESEARCHER_PUBLICATION : ""
    OPPORTUNITY ||--o{ OPPORTUNITY_GROUP : ""
    RESEARCH_GROUP ||--o{ OPPORTUNITY_GROUP : ""
```

| Tabla / columna | Clave natural | Notas |
|---|---|---|
| `university.image_url`, `image_credit`, `logo_url` | — | Solo imágenes con licencia libre; `image_credit` obligatorio si hay imagen. `latitude`/`longitude` ya existían (SCRUM-89) |
| `research_group.active`, `last_seen_at` | — | `pipeline.load` marca `active = false` los grupos que ya no vienen en la fuente de su universidad (SCRUM-126) |
| `project` | (`source`, `external_id`) | CORDIS, AEI… `programme`, fechas, `budget_eur`, `embedding vector(384)` |
| `group_project` | (`group_id`, `project_id`) | `role`: `coordinator` \| `participant` \| `unknown` |
| `publication` | `openalex_id` o `doi` (únicos; al menos uno) | OpenAlex: `year`, `venue`, `pub_type`, `cited_by_count` |
| `group_publication` | (`group_id`, `publication_id`) | |
| `researcher_publication` | (`researcher_id`, `publication_id`) | `author_position` (1 = primer autor) |
| `opportunity` | (`source`, `url`) | `type`: `phd` \| `postdoc` \| `contract` \| `grant` \| `internship` \| `scholarship` \| `other`; `status`: `open` \| `upcoming` \| `closed`; `deadline`, `level`, `eligibility`, `embedding vector(384)` |
| `opportunity_group` | (`opportunity_id`, `group_id`) | `score` de afinidad (0..1) |
| `source_record` | (`entity_type`, `entity_id`, `source_name`, `source_url`) | Trazabilidad multi-fuente: `retrieved_at` y `raw_hash` (sha256 del registro crudo) |

## Capacidades de los grupos (SCRUM-128)

"Qué sabe hacer la universidad": capacidades de I+D, servicios científico-técnicos, oferta tecnológica (patentes,
software) e infraestructuras de cada grupo. Es la entidad `Capability` del diseño original y alimenta la variable
`capability_match` del ranking (`docs/desarrollo/ranking.md`).

```mermaid
erDiagram
    RESEARCH_GROUP ||--o{ CAPABILITY : "ofrece"
    CAPABILITY {
        bigint id PK
        bigint group_id FK
        text name "UNIQUE(group_id, name)"
        text description "nullable"
        text kind "capability|service|technology|infrastructure|other"
        text source_url "NOT NULL: ficha de la capacidad o, si no tiene, la del grupo"
        timestamptz retrieved_at
        vector embedding "384, oculta en la Data API"
    }
```

| Columna | Notas |
|---|---|
| `kind` | `capability` (capacidad de I+D), `service` (servicio científico-técnico), `technology` (patente, software, oferta tecnológica), `infrastructure` (equipamiento), `other` |
| `embedding`, `embedding_model`, `embedding_text_md5` | Como en `research_line`: `pipeline.embed` solo recalcula las nuevas o modificadas |
| `search_tsv` | Generada: nombre (peso A) + descripción (B), sin acentos |

- Índices: `capability_group_idx` (FK), `capability_tsv_idx` (GIN) y `capability_embedding_idx` (HNSW coseno).
- Trigger `updated_at` y RLS de lectura pública sin `embedding` ni `search_tsv` (`db/rls.sql`).
- Carga (`pipeline.load`): upsert por (grupo, nombre); en los grupos presentes en el dataset se borran las
  capacidades que la fuente ya no publica (son atributos del grupo). Un dataset sin `capabilities.csv` (anterior a
  SCRUM-128) no las toca.

| Fuente | Qué se carga como capacidad |
|---|---|
| UPV (eXplora) | "Servicios de I+D" (`service`, con la descripción de su ficha), "Patentes" y "Software" (`technology`) de la ficha de estructura |
| UV (OCT) | "Objectius CT" (objetivos de transferencia) de la ficha de grupo (`capability`, sin descripción) |
| UC3M, UGR, UPM, UA, Dialnet CRIS | Sin capacidades por ahora (ver `docs/fuentes/*.md`) |

## Huecos del diseño original (SCRUM-129)

Todo aditivo e idempotente en `db/create_schema.sql` (+ `db/rls.sql`).

| Cambio | Detalle |
|---|---|
| `opportunity.type` | El CHECK admite además `tfg`, `tfm` y `hosting_offer` (informe §18). Se recrea con `DROP CONSTRAINT IF EXISTS` + `ADD`. `pipeline/opportunities/model.py` clasifica por texto (AEI/BDNS): «TFG / trabajo fin de grado» → `tfg`, «TFM / trabajo fin de máster» → `tfm`, «grupo/centro/entidad de acogida», «hosting offer», «expression of interest» → `hosting_offer`. |
| `organizational_unit` | (§11) `id`, `university_id` FK, `name`, `type` ∈ faculty/school/department/institute/centre/other, `parent_unit_id` FK a sí misma (NULL), `source_url`, `retrieved_at`, `UNIQUE(university_id, name)`. Lectura pública por RLS. |
| `research_group.unit_id` | FK NULL a `organizational_unit`. `pipeline.load` crea las unidades a partir de `parent_unit` (nombre con espacios normalizados; tipo deducido del nombre: facultad/escuela/departamento/instituto/centro) y de las estructuras `group_type` institute/department/centre, y enlaza cada grupo con la unidad de su `parent_unit`. Sin tocar conectores. `parent_unit_id` queda NULL hasta que una fuente dé la jerarquía. |
| `research_line.keywords` | `text[]`, máx. 8 términos por TF-IDF dentro de cada universidad (nombre ×2 + descripción, sin stopwords es/ca/en). `pipeline/keywords.py`, invocado por `pipeline.load`; también `uv run python -m pipeline.keywords` para recalcular todo. |
| `research_line.keywords_tsv` | (SCRUM-136) `tsvector` = `setweight(to_tsvector('simple', f_unaccent(keywords unidas)), 'B')` (función `gpr_keywords_tsv`), mantenida por el trigger `research_line_keywords_tsv` (BEFORE INSERT OR UPDATE OF keywords) e índice GIN `research_line_keywords_tsv_idx`. **No** se recreó la columna generada `search_tsv` (reescribiría la tabla con bloqueo exclusivo). Las funciones de `db/search.sql` filtran con `search_tsv @@ q OR keywords_tsv @@ q` (usa ambos índices) y puntúan con `ts_rank(search_tsv \|\| keywords_tsv, q)`. Oculta a anon (permisos de columna). Peso elegido con el benchmark sobre el dataset 2026-11-07 (8 consultas): con **B** la léxica queda igual (P@5 0,375, MRR 0,766) y conceptos casi igual (nDCG@5 0,663 → 0,660); con **A** la léxica mejora MRR 0,766 → 0,813 y nDCG@5 0,387 → 0,450 pero baja P@5 0,375 → 0,325 (y conceptos P@5 0,575 → 0,55). Como las keywords salen del propio nombre y descripción, su aporte real es de recall (variantes y términos que solo estén en las keywords). |
| `project.funder` | Financiador. CORDIS → `European Commission (<programa>)` en `pipeline.cordis_load` (y relleno de filas existentes en el propio SQL); `source = 'aei'` → «Agencia Estatal de Investigación». |
| `recommendation_feedback` | (REC-10) `id`, `created_at`, `query`, `group_id` FK, `rating` ∈ {-1, 1}, `comment` NULL, `weights_version`, `session_hash`. **Sin datos personales** (ni IP ni usuario; `session_hash` es aleatorio por pestaña). RLS activado **sin políticas**: la Data API no puede leerla ni escribirla; solo el backend (`POST /feedback`). |
