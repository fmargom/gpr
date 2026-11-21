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
    FOREACH t IN ARRAY ARRAY['university','research_group','research_line','researcher'] LOOP
        EXECUTE format('DROP TRIGGER IF EXISTS %1$s_set_updated_at ON %1$I', t);
        EXECUTE format('CREATE TRIGGER %1$s_set_updated_at BEFORE UPDATE ON %1$I
                        FOR EACH ROW EXECUTE FUNCTION public.set_updated_at()', t);
    END LOOP;
END
$$;
