-- =============================================================================
-- create_schema.sql — Esquema MVP (SCRUM-28)
--
-- Idempotente: se puede ejecutar N veces en local o en Supabase sin errores.
-- Sustituye a las migraciones con Alembic (ver docs/gestion/registro-riesgos-decisiones.md, D-08).
--
-- Uso:
--   psql "$DATABASE_URL" -v ON_ERROR_STOP=1 -f db/create_schema.sql
--
-- Modelo: docs/modelo-datos/modelo-datos.md (SCRUM-26, SCRUM-27)
-- =============================================================================

-- En Supabase las extensiones viven en el esquema "extensions"; en local se crea si no existe.
SET client_min_messages = warning;
CREATE SCHEMA IF NOT EXISTS extensions;
CREATE EXTENSION IF NOT EXISTS vector   WITH SCHEMA extensions;
CREATE EXTENSION IF NOT EXISTS unaccent WITH SCHEMA extensions;

SET search_path = public, extensions;

-- -----------------------------------------------------------------------------
-- f_unaccent: envoltorio IMMUTABLE de unaccent() para poder usarlo en columnas
-- generadas e índices. Se localiza dinámicamente el esquema donde está instalada
-- la extensión (public en algunos entornos locales, extensions en Supabase).
-- -----------------------------------------------------------------------------
DO $$
DECLARE
    ext_schema text;
BEGIN
    SELECT n.nspname INTO ext_schema
    FROM pg_extension e JOIN pg_namespace n ON n.oid = e.extnamespace
    WHERE e.extname = 'unaccent';

    EXECUTE format(
        'CREATE OR REPLACE FUNCTION public.f_unaccent(text) RETURNS text
           LANGUAGE sql IMMUTABLE PARALLEL SAFE STRICT
           SET search_path = public, extensions
           AS $f$ SELECT %1$I.unaccent(%2$L::regdictionary, $1) $f$',
        ext_schema, ext_schema || '.unaccent');
END
$$;

-- -----------------------------------------------------------------------------
-- Tipos enumerados (como CHECK para que sean fáciles de ampliar sin ALTER TYPE)
-- -----------------------------------------------------------------------------
-- group_type:  group | institute | department | centre | other
-- member role: director | member | collaborator | unknown
-- language:    es | ca | en | NULL (desconocido)

-- -----------------------------------------------------------------------------
-- university
-- -----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS university (
    id            bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    code          text        NOT NULL UNIQUE,            -- 'UPV', 'UV', 'UC3M'
    name          text        NOT NULL,
    short_name    text,
    city          text        NOT NULL,
    region        text,
    ror_id        text        UNIQUE,                     -- https://ror.org/xxxx (SCRUM-37)
    website       text,
    source_url    text        NOT NULL,                   -- portal de investigación usado como fuente
    retrieved_at  timestamptz NOT NULL DEFAULT now(),
    created_at    timestamptz NOT NULL DEFAULT now(),
    updated_at    timestamptz NOT NULL DEFAULT now()
);

-- -----------------------------------------------------------------------------
-- research_group
-- Un "grupo" del MVP es la unidad que tiene líneas de investigación. En UPV
-- (eXplora) esa unidad es la estructura (instituto/departamento/centro): se
-- distingue con group_type. Ver decisión D-11.
-- -----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS research_group (
    id            bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    university_id bigint      NOT NULL REFERENCES university(id) ON DELETE CASCADE,
    external_id   text        NOT NULL,                   -- id en la fuente (p.ej. 'grp2281', 'PRHLT')
    name          text        NOT NULL,
    acronym       text,
    group_type    text        NOT NULL DEFAULT 'group'
                  CHECK (group_type IN ('group','institute','department','centre','other')),
    description   text,
    area          text,                                   -- área temática según la fuente
    parent_unit   text,                                   -- departamento/instituto al que pertenece (texto libre MVP)
    website       text,                                   -- web propia del grupo, si existe
    language      text        CHECK (language IN ('es','ca','en')),
    official_url  text        NOT NULL,                   -- ficha oficial (trazabilidad)
    source_url    text        NOT NULL,                   -- URL desde la que se extrajo
    retrieved_at  timestamptz NOT NULL DEFAULT now(),
    embedding     vector(384),                            -- modelo multilingüe único (D-12)
    search_tsv    tsvector GENERATED ALWAYS AS (
                      setweight(to_tsvector('simple', f_unaccent(coalesce(name, ''))),        'A') ||
                      setweight(to_tsvector('simple', f_unaccent(coalesce(acronym, ''))),     'A') ||
                      setweight(to_tsvector('simple', f_unaccent(coalesce(area, ''))),        'C') ||
                      setweight(to_tsvector('simple', f_unaccent(coalesce(description, ''))), 'B')
                  ) STORED,
    created_at    timestamptz NOT NULL DEFAULT now(),
    updated_at    timestamptz NOT NULL DEFAULT now(),
    UNIQUE (university_id, external_id)
);

-- -----------------------------------------------------------------------------
-- research_line
-- -----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS research_line (
    id            bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    group_id      bigint      NOT NULL REFERENCES research_group(id) ON DELETE CASCADE,
    external_id   text,                                   -- muchas fuentes no dan id de línea
    name          text        NOT NULL,
    description   text,
    category      text,                                   -- agrupación de la fuente (p.ej. ámbito en UPV)
    language      text        CHECK (language IN ('es','ca','en')),
    source_url    text        NOT NULL,
    retrieved_at  timestamptz NOT NULL DEFAULT now(),
    embedding     vector(384),
    search_tsv    tsvector GENERATED ALWAYS AS (
                      setweight(to_tsvector('simple', f_unaccent(coalesce(name, ''))),        'A') ||
                      setweight(to_tsvector('simple', f_unaccent(coalesce(category, ''))),    'C') ||
                      setweight(to_tsvector('simple', f_unaccent(coalesce(description, ''))), 'B')
                  ) STORED,
    created_at    timestamptz NOT NULL DEFAULT now(),
    updated_at    timestamptz NOT NULL DEFAULT now(),
    -- sin id externo, una línea se identifica por su nombre dentro del grupo
    UNIQUE (group_id, name)
);

-- -----------------------------------------------------------------------------
-- researcher
-- Política de privacidad (D-13): no se almacenan emails ni teléfonos.
-- -----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS researcher (
    id              bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    university_id   bigint      NOT NULL REFERENCES university(id) ON DELETE CASCADE,
    external_id     text,                                 -- id en la fuente, si existe (p.ej. 'inv50475')
    full_name       text        NOT NULL,                 -- tal cual aparece en la fuente
    normalized_name text        NOT NULL,                 -- minúsculas, sin acentos, "apellidos, nombre"
    orcid           text        UNIQUE,
    position        text,                                 -- categoría (PDI-Titular, etc.)
    profile_url     text,
    source_url      text        NOT NULL,
    retrieved_at    timestamptz NOT NULL DEFAULT now(),
    created_at      timestamptz NOT NULL DEFAULT now(),
    updated_at      timestamptz NOT NULL DEFAULT now()
);

-- Unicidad: por id externo si existe; si no, por nombre normalizado dentro de la universidad.
CREATE UNIQUE INDEX IF NOT EXISTS researcher_univ_external_uq
    ON researcher (university_id, external_id) WHERE external_id IS NOT NULL;
CREATE UNIQUE INDEX IF NOT EXISTS researcher_univ_name_uq
    ON researcher (university_id, normalized_name) WHERE external_id IS NULL;

-- -----------------------------------------------------------------------------
-- group_researcher (N:M con rol) — SCRUM-27
-- -----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS group_researcher (
    group_id      bigint      NOT NULL REFERENCES research_group(id) ON DELETE CASCADE,
    researcher_id bigint      NOT NULL REFERENCES researcher(id)     ON DELETE CASCADE,
    role          text        NOT NULL DEFAULT 'member'
                  CHECK (role IN ('director','member','collaborator','unknown')),
    source_url    text        NOT NULL,
    retrieved_at  timestamptz NOT NULL DEFAULT now(),
    PRIMARY KEY (group_id, researcher_id)
);

-- -----------------------------------------------------------------------------
-- Sprint 2: columnas añadidas (siempre ADD COLUMN IF NOT EXISTS: la BD es compartida por Dev y Prod, R-12)
-- -----------------------------------------------------------------------------
-- Coordenadas del campus principal, para el mapa del informe (SCRUM-89)
ALTER TABLE university ADD COLUMN IF NOT EXISTS latitude  double precision;
ALTER TABLE university ADD COLUMN IF NOT EXISTS longitude double precision;

-- Embeddings (SCRUM-44): con qué modelo y sobre qué texto se calculó cada vector, para no recalcularlo
ALTER TABLE research_group ADD COLUMN IF NOT EXISTS embedding_model    text;
ALTER TABLE research_group ADD COLUMN IF NOT EXISTS embedding_text_md5 text;
ALTER TABLE research_line  ADD COLUMN IF NOT EXISTS embedding_model    text;
ALTER TABLE research_line  ADD COLUMN IF NOT EXISTS embedding_text_md5 text;

-- Calidad (SCRUM-39): los duplicados y las líneas sin texto útil se MARCAN, no se borran
--   research_line.quality_flags: 'empty' (sin texto útil) · 'placeholder_description' · 'repeated_description'
ALTER TABLE research_group ADD COLUMN IF NOT EXISTS duplicate_of bigint REFERENCES research_group(id) ON DELETE SET NULL;
ALTER TABLE researcher     ADD COLUMN IF NOT EXISTS duplicate_of bigint REFERENCES researcher(id)     ON DELETE SET NULL;
ALTER TABLE research_line  ADD COLUMN IF NOT EXISTS quality_flags text[] NOT NULL DEFAULT '{}';

-- ODS (SCRUM-92): Objetivos de Desarrollo Sostenible de cada línea (1..17) y su similitud, en el mismo orden.
-- Vacío = sin ODS claro (no se fuerza ninguna asignación).
ALTER TABLE research_line  ADD COLUMN IF NOT EXISTS sdg        smallint[] NOT NULL DEFAULT '{}';
ALTER TABLE research_line  ADD COLUMN IF NOT EXISTS sdg_scores real[]     NOT NULL DEFAULT '{}';

-- Vigencia (SCRUM-126): pipeline.load marca active = false los grupos que ya no aparecen en la fuente
-- de su universidad (no se borran) y actualiza last_seen_at en cada carga en la que sí aparecen.
ALTER TABLE research_group ADD COLUMN IF NOT EXISTS active       boolean NOT NULL DEFAULT true;
ALTER TABLE research_group ADD COLUMN IF NOT EXISTS last_seen_at timestamptz;

-- -----------------------------------------------------------------------------
-- Índices
-- -----------------------------------------------------------------------------
-- Claves foráneas
CREATE INDEX IF NOT EXISTS research_group_university_idx   ON research_group (university_id);
CREATE INDEX IF NOT EXISTS research_line_group_idx         ON research_line (group_id);
CREATE INDEX IF NOT EXISTS researcher_university_idx       ON researcher (university_id);
CREATE INDEX IF NOT EXISTS group_researcher_researcher_idx ON group_researcher (researcher_id);

-- Filtro por ciudad (SCRUM-42)
CREATE INDEX IF NOT EXISTS university_city_idx ON university (city);

-- Búsqueda de texto (SCRUM-41)
CREATE INDEX IF NOT EXISTS research_group_tsv_idx ON research_group USING gin (search_tsv);
CREATE INDEX IF NOT EXISTS research_line_tsv_idx  ON research_line  USING gin (search_tsv);

-- Búsqueda vectorial (coseno). HNSW no requiere datos previos para construirse.
CREATE INDEX IF NOT EXISTS research_group_embedding_idx
    ON research_group USING hnsw (embedding vector_cosine_ops);
CREATE INDEX IF NOT EXISTS research_line_embedding_idx
    ON research_line  USING hnsw (embedding vector_cosine_ops);

-- -----------------------------------------------------------------------------
-- Sprint 3 (SCRUM-98): proyectos, publicaciones, oportunidades y trazabilidad de fuentes.
-- Solo aditivo (CREATE TABLE / ADD COLUMN IF NOT EXISTS): la BD es compartida (R-12).
-- -----------------------------------------------------------------------------
-- Imagen y logo de la universidad (solo con licencia libre; el crédito es obligatorio si hay imagen)
ALTER TABLE university ADD COLUMN IF NOT EXISTS image_url    text;
ALTER TABLE university ADD COLUMN IF NOT EXISTS image_credit text;
ALTER TABLE university ADD COLUMN IF NOT EXISTS logo_url     text;

-- Proyectos de investigación (CORDIS, AEI, ...). Clave natural: (source, external_id).
CREATE TABLE IF NOT EXISTS project (
    id            bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    source        text        NOT NULL,                   -- 'cordis', 'aei', ...
    external_id   text        NOT NULL,                   -- id en la fuente
    title         text        NOT NULL,
    acronym       text,
    description   text,
    programme     text,                                   -- p.ej. 'HORIZON-EU', 'Plan Estatal'
    start_date    date,
    end_date      date,
    budget_eur    numeric(14, 2),
    url           text,
    source_url    text        NOT NULL,
    retrieved_at  timestamptz NOT NULL DEFAULT now(),
    embedding     vector(384),
    created_at    timestamptz NOT NULL DEFAULT now(),
    updated_at    timestamptz NOT NULL DEFAULT now(),
    UNIQUE (source, external_id)
);

CREATE TABLE IF NOT EXISTS group_project (
    group_id      bigint      NOT NULL REFERENCES research_group(id) ON DELETE CASCADE,
    project_id    bigint      NOT NULL REFERENCES project(id)        ON DELETE CASCADE,
    role          text        NOT NULL DEFAULT 'participant'
                  CHECK (role IN ('coordinator','participant','unknown')),
    source_url    text        NOT NULL,
    retrieved_at  timestamptz NOT NULL DEFAULT now(),
    PRIMARY KEY (group_id, project_id)
);

-- Publicaciones (OpenAlex). Clave natural: openalex_id (o doi).
CREATE TABLE IF NOT EXISTS publication (
    id             bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    openalex_id    text        UNIQUE,                    -- 'W2741809807'
    doi            text        UNIQUE,                    -- en minúsculas, sin 'https://doi.org/'
    title          text        NOT NULL,
    abstract       text,
    year           smallint,
    venue          text,
    pub_type       text,                                  -- 'article', 'book-chapter', ...
    cited_by_count integer     NOT NULL DEFAULT 0,
    url            text,
    source_url     text        NOT NULL,
    retrieved_at   timestamptz NOT NULL DEFAULT now(),
    created_at     timestamptz NOT NULL DEFAULT now(),
    updated_at     timestamptz NOT NULL DEFAULT now(),
    CHECK (openalex_id IS NOT NULL OR doi IS NOT NULL)
);

-- SCRUM-104: temas OpenAlex (hasta 5, separados por '; ')
ALTER TABLE publication ADD COLUMN IF NOT EXISTS topics text;

CREATE TABLE IF NOT EXISTS group_publication (
    group_id       bigint      NOT NULL REFERENCES research_group(id) ON DELETE CASCADE,
    publication_id bigint      NOT NULL REFERENCES publication(id)    ON DELETE CASCADE,
    source_url     text        NOT NULL,
    retrieved_at   timestamptz NOT NULL DEFAULT now(),
    PRIMARY KEY (group_id, publication_id)
);

CREATE TABLE IF NOT EXISTS researcher_publication (
    researcher_id   bigint      NOT NULL REFERENCES researcher(id)  ON DELETE CASCADE,
    publication_id  bigint      NOT NULL REFERENCES publication(id) ON DELETE CASCADE,
    author_position smallint,                             -- 1 = primer autor
    source_url      text        NOT NULL,
    retrieved_at    timestamptz NOT NULL DEFAULT now(),
    PRIMARY KEY (researcher_id, publication_id)
);

-- Oportunidades (EURAXESS, AEI/BDNS, ...). Clave natural: (source, url).
CREATE TABLE IF NOT EXISTS opportunity (
    id            bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    type          text        NOT NULL DEFAULT 'other'
                  CHECK (type IN ('phd','postdoc','contract','grant','internship','scholarship','other')),
    title         text        NOT NULL,
    organization  text,
    description   text,
    eligibility   text,
    level         text,                                   -- 'grado', 'master', 'doctorado', 'postdoc', ...
    location      text,
    deadline      date,
    status        text        NOT NULL DEFAULT 'open'
                  CHECK (status IN ('open','upcoming','closed')),
    url           text        NOT NULL,
    source        text        NOT NULL,                   -- 'euraxess', 'bdns', ...
    source_url    text        NOT NULL,
    retrieved_at  timestamptz NOT NULL DEFAULT now(),
    embedding     vector(384),
    created_at    timestamptz NOT NULL DEFAULT now(),
    updated_at    timestamptz NOT NULL DEFAULT now(),
    UNIQUE (source, url)
);

CREATE TABLE IF NOT EXISTS opportunity_group (
    opportunity_id bigint NOT NULL REFERENCES opportunity(id)    ON DELETE CASCADE,
    group_id       bigint NOT NULL REFERENCES research_group(id) ON DELETE CASCADE,
    score          real,                                  -- afinidad calculada (0..1)
    PRIMARY KEY (opportunity_id, group_id)
);

-- Trazabilidad: de qué fuente(s) viene cada fila y con qué contenido (hash del registro crudo).
CREATE TABLE IF NOT EXISTS source_record (
    id            bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    entity_type   text        NOT NULL,                   -- 'research_group', 'project', 'publication', ...
    entity_id     bigint      NOT NULL,
    source_name   text        NOT NULL,                   -- 'upv-explora', 'openalex', 'cordis', ...
    source_url    text        NOT NULL,
    retrieved_at  timestamptz NOT NULL DEFAULT now(),
    raw_hash      text,                                   -- sha256 del registro crudo
    UNIQUE (entity_type, entity_id, source_name, source_url)
);

CREATE INDEX IF NOT EXISTS group_project_project_idx         ON group_project (project_id);
CREATE INDEX IF NOT EXISTS group_publication_publication_idx ON group_publication (publication_id);
CREATE INDEX IF NOT EXISTS researcher_publication_pub_idx    ON researcher_publication (publication_id);
CREATE INDEX IF NOT EXISTS opportunity_group_group_idx       ON opportunity_group (group_id);
CREATE INDEX IF NOT EXISTS opportunity_status_deadline_idx   ON opportunity (status, deadline);
CREATE INDEX IF NOT EXISTS publication_year_idx              ON publication (year);
CREATE INDEX IF NOT EXISTS project_embedding_idx     ON project     USING hnsw (embedding vector_cosine_ops);
CREATE INDEX IF NOT EXISTS opportunity_embedding_idx ON opportunity USING hnsw (embedding vector_cosine_ops);

-- -----------------------------------------------------------------------------
-- capability (SCRUM-128): "qué sabe hacer" el grupo — capacidades de I+D, servicios
-- científico-técnicos, oferta tecnológica (patentes, software) e infraestructuras.
-- Clave natural (group_id, name), como research_line. Solo aditivo.
-- -----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS capability (
    id                 bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    group_id           bigint      NOT NULL REFERENCES research_group(id) ON DELETE CASCADE,
    name               text        NOT NULL,
    description        text,
    kind               text        NOT NULL DEFAULT 'capability'
                       CHECK (kind IN ('capability','service','technology','infrastructure','other')),
    source_url         text        NOT NULL,
    retrieved_at       timestamptz NOT NULL DEFAULT now(),
    embedding          vector(384),
    embedding_model    text,
    embedding_text_md5 text,
    search_tsv         tsvector GENERATED ALWAYS AS (
                           setweight(to_tsvector('simple', f_unaccent(coalesce(name, ''))),        'A') ||
                           setweight(to_tsvector('simple', f_unaccent(coalesce(description, ''))), 'B')
                       ) STORED,
    created_at         timestamptz NOT NULL DEFAULT now(),
    updated_at         timestamptz NOT NULL DEFAULT now(),
    UNIQUE (group_id, name)
);

CREATE INDEX IF NOT EXISTS capability_group_idx     ON capability (group_id);
CREATE INDEX IF NOT EXISTS capability_tsv_idx       ON capability USING gin (search_tsv);
CREATE INDEX IF NOT EXISTS capability_embedding_idx ON capability USING hnsw (embedding vector_cosine_ops);

-- -----------------------------------------------------------------------------
-- SCRUM-129: huecos del diseño original (todo aditivo e idempotente)
-- -----------------------------------------------------------------------------
-- §18: oportunidades de TFG, TFM y ofertas de acogida (hosting_offer)
ALTER TABLE opportunity DROP CONSTRAINT IF EXISTS opportunity_type_check;
ALTER TABLE opportunity ADD CONSTRAINT opportunity_type_check
    CHECK (type IN ('phd','postdoc','contract','grant','internship','scholarship','tfg','tfm','hosting_offer','other'));

-- §11: unidades organizativas (facultad, escuela, departamento, instituto, centro). pipeline.load la rellena a partir
-- de research_group.parent_unit y de las estructuras (group_type institute/department/centre).
CREATE TABLE IF NOT EXISTS organizational_unit (
    id             bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    university_id  bigint      NOT NULL REFERENCES university(id) ON DELETE CASCADE,
    name           text        NOT NULL,
    type           text        NOT NULL DEFAULT 'other'
                   CHECK (type IN ('faculty','school','department','institute','centre','other')),
    parent_unit_id bigint      REFERENCES organizational_unit(id) ON DELETE SET NULL,
    source_url     text,
    retrieved_at   timestamptz NOT NULL DEFAULT now(),
    UNIQUE (university_id, name)
);
ALTER TABLE research_group ADD COLUMN IF NOT EXISTS unit_id bigint REFERENCES organizational_unit(id) ON DELETE SET NULL;
CREATE INDEX IF NOT EXISTS research_group_unit_idx ON research_group (unit_id);

-- Palabras clave de cada línea (máx. 8, calculadas en pipeline.keywords)
ALTER TABLE research_line ADD COLUMN IF NOT EXISTS keywords text[] NOT NULL DEFAULT '{}';

-- SCRUM-136: las keywords cuentan en la búsqueda léxica con peso B (A mejoraba MRR/nDCG pero bajaba P@5 del
-- benchmark; B lo deja igual: docs/modelo-datos/modelo-datos.md). No se recrea la columna generada search_tsv
-- (reescribe la tabla con bloqueo exclusivo): se añade keywords_tsv, mantenida por un trigger cuando cambian las
-- keywords, con su propio índice GIN. Las funciones de db/search.sql buscan en search_tsv OR keywords_tsv y
-- puntúan sobre search_tsv || keywords_tsv. Aditivo e idempotente (el relleno solo toca filas desfasadas).
ALTER TABLE research_line ADD COLUMN IF NOT EXISTS keywords_tsv tsvector;
CREATE OR REPLACE FUNCTION public.gpr_keywords_tsv(kw text[]) RETURNS tsvector
LANGUAGE sql IMMUTABLE PARALLEL SAFE
SET search_path = public, extensions
AS $$
  SELECT setweight(to_tsvector('simple', public.f_unaccent(array_to_string(coalesce(kw, '{}'::text[]), ' '))), 'B')
$$;
CREATE OR REPLACE FUNCTION public.research_line_set_keywords_tsv() RETURNS trigger
LANGUAGE plpgsql
SET search_path = public, extensions
AS $$
BEGIN
    NEW.keywords_tsv := public.gpr_keywords_tsv(NEW.keywords);
    RETURN NEW;
END
$$;
DROP TRIGGER IF EXISTS research_line_keywords_tsv ON research_line;
CREATE TRIGGER research_line_keywords_tsv BEFORE INSERT OR UPDATE OF keywords ON research_line
    FOR EACH ROW EXECUTE FUNCTION public.research_line_set_keywords_tsv();
UPDATE research_line SET keywords_tsv = public.gpr_keywords_tsv(keywords)
    WHERE keywords_tsv IS DISTINCT FROM public.gpr_keywords_tsv(keywords);
CREATE INDEX IF NOT EXISTS research_line_keywords_tsv_idx ON research_line USING gin (keywords_tsv);

-- Financiador del proyecto ('European Commission', 'Agencia Estatal de Investigación', ...)
ALTER TABLE project ADD COLUMN IF NOT EXISTS funder text;
UPDATE project SET funder = 'European Commission (' || coalesce(programme, '?') || ')'
    WHERE source = 'cordis' AND funder IS NULL;
UPDATE project SET funder = 'Agencia Estatal de Investigación'
    WHERE source = 'aei' AND funder IS NULL;

-- REC-10: valoración humana de las recomendaciones. SIN datos personales: ni IP ni usuario; session_hash es un
-- identificador aleatorio de sesión generado en el navegador (solo para agrupar votos de una misma visita).
CREATE TABLE IF NOT EXISTS recommendation_feedback (
    id              bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    created_at      timestamptz NOT NULL DEFAULT now(),
    query           text        NOT NULL,
    group_id        bigint      NOT NULL REFERENCES research_group(id) ON DELETE CASCADE,
    rating          smallint    NOT NULL CHECK (rating IN (-1, 1)),
    comment         text,
    weights_version text,
    session_hash    text
);
CREATE INDEX IF NOT EXISTS recommendation_feedback_group_idx ON recommendation_feedback (group_id);

-- -----------------------------------------------------------------------------
-- updated_at automático
-- -----------------------------------------------------------------------------
CREATE OR REPLACE FUNCTION public.set_updated_at() RETURNS trigger
LANGUAGE plpgsql
SET search_path = public, extensions
AS $$
BEGIN
    NEW.updated_at := now();
    RETURN NEW;
END
$$;

DO $$
DECLARE
    t text;
BEGIN
    FOREACH t IN ARRAY ARRAY['university','research_group','research_line','researcher',
                            'project','publication','opportunity','capability'] LOOP
        EXECUTE format('DROP TRIGGER IF EXISTS %1$s_set_updated_at ON %1$I', t);
        EXECUTE format('CREATE TRIGGER %1$s_set_updated_at BEFORE UPDATE ON %1$I
                        FOR EACH ROW EXECUTE FUNCTION public.set_updated_at()', t);
    END LOOP;
END
$$;
