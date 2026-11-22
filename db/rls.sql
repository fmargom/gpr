-- =============================================================================
-- rls.sql — Seguridad de la API REST de Supabase (SCRUM-58). Idempotente.
--
-- * RLS activado en todas las tablas del MVP.
-- * Solo lectura (SELECT) para los roles de la Data API: anon y authenticated.
--   No hay políticas de escritura: las cargas se hacen con DATABASE_URL (rol postgres,
--   que ignora RLS) desde pipeline/load.py.
-- * Columnas internas ocultas por permisos de columna: `embedding`, `search_tsv` y `keywords_tsv` (SCRUM-136).
--   Consecuencia: en supabase-js hay que listar columnas (no usar select('*')).
-- * Las funciones de búsqueda no se exponen por RPC: la búsqueda va por FastAPI (/search).
--
-- En local (Docker) crea los roles anon/authenticated si no existen, para poder probarlo.
-- =============================================================================

SET client_min_messages = warning;

DO $$
BEGIN
  IF NOT EXISTS (SELECT FROM pg_roles WHERE rolname = 'anon') THEN CREATE ROLE anon NOLOGIN; END IF;
  IF NOT EXISTS (SELECT FROM pg_roles WHERE rolname = 'authenticated') THEN CREATE ROLE authenticated NOLOGIN; END IF;
END
$$;

GRANT USAGE ON SCHEMA public TO anon, authenticated;

DO $$
DECLARE
  t text;
BEGIN
  FOREACH t IN ARRAY ARRAY['university','research_group','research_line','researcher','group_researcher',
                         'project','group_project','publication','group_publication','researcher_publication',
                         'opportunity','opportunity_group','source_record','capability'] LOOP
    EXECUTE format('ALTER TABLE public.%I ENABLE ROW LEVEL SECURITY', t);
    EXECUTE format('DROP POLICY IF EXISTS "lectura publica" ON public.%I', t);
    EXECUTE format('CREATE POLICY "lectura publica" ON public.%I FOR SELECT TO anon, authenticated USING (true)', t);
    -- Supabase concede ALL a anon/authenticated por defecto en public: se retira todo...
    EXECUTE format('REVOKE ALL ON public.%I FROM anon, authenticated', t);
  END LOOP;
END
$$;

-- ...y se concede SELECT solo sobre las columnas públicas.
GRANT SELECT ON public.university, public.researcher, public.group_researcher TO anon, authenticated;
GRANT SELECT ON public.group_project, public.publication, public.group_publication, public.researcher_publication,
                public.opportunity_group, public.source_record TO anon, authenticated;

-- SCRUM-98: project y opportunity, sin `embedding`
GRANT SELECT (id, source, external_id, title, acronym, description, programme, start_date, end_date, budget_eur,
              url, source_url, retrieved_at, created_at, updated_at)
  ON public.project TO anon, authenticated;

GRANT SELECT (id, type, title, organization, description, eligibility, level, location, deadline, status, url,
              source, source_url, retrieved_at, created_at, updated_at)
  ON public.opportunity TO anon, authenticated;

GRANT SELECT (id, university_id, external_id, name, acronym, group_type, description, area, parent_unit,
              website, language, official_url, source_url, retrieved_at, created_at, updated_at, duplicate_of,
              active, last_seen_at)
  ON public.research_group TO anon, authenticated;

GRANT SELECT (id, group_id, external_id, name, description, category, language, source_url, retrieved_at,
              created_at, updated_at, quality_flags, sdg, sdg_scores)
  ON public.research_line TO anon, authenticated;

-- SCRUM-128: capability, sin `embedding` ni `search_tsv`
GRANT SELECT (id, group_id, name, description, kind, source_url, retrieved_at, created_at, updated_at)
  ON public.capability TO anon, authenticated;

-- SCRUM-129: unidades organizativas (lectura pública) y columnas nuevas.
ALTER TABLE public.organizational_unit ENABLE ROW LEVEL SECURITY;
DROP POLICY IF EXISTS "lectura publica" ON public.organizational_unit;
CREATE POLICY "lectura publica" ON public.organizational_unit FOR SELECT TO anon, authenticated USING (true);
REVOKE ALL ON public.organizational_unit FROM anon, authenticated;
GRANT SELECT ON public.organizational_unit TO anon, authenticated;
GRANT SELECT (unit_id) ON public.research_group TO anon, authenticated;
GRANT SELECT (keywords) ON public.research_line TO anon, authenticated;
GRANT SELECT (funder) ON public.project TO anon, authenticated;

-- recommendation_feedback: RLS activado y SIN políticas => la Data API (anon/authenticated) no lee ni escribe.
-- Solo el backend (POST /feedback, rol postgres) inserta; la lectura es para evaluation/feedback_report.py.
ALTER TABLE public.recommendation_feedback ENABLE ROW LEVEL SECURITY;
REVOKE ALL ON public.recommendation_feedback FROM anon, authenticated;

-- Funciones: fuera del alcance de la Data API (se usan desde FastAPI con el rol postgres).
REVOKE EXECUTE ON FUNCTION public.search_lexical(text, text[], text[], integer, integer, text[]) FROM PUBLIC, anon, authenticated;
REVOKE EXECUTE ON FUNCTION public.search_semantic(extensions.vector, text[], text[], integer) FROM PUBLIC, anon, authenticated;
REVOKE EXECUTE ON FUNCTION public.gpr_filtered_groups(text[], text[]) FROM PUBLIC, anon, authenticated;
REVOKE EXECUTE ON FUNCTION public.search_concepts(jsonb, text[], text[], integer, text[]) FROM PUBLIC, anon, authenticated;
REVOKE EXECUTE ON FUNCTION public.search_semantic_groups(extensions.vector, text[], text[], integer, integer, text[], real) FROM PUBLIC, anon, authenticated;
REVOKE EXECUTE ON FUNCTION public.gpr_semantic_scores(extensions.vector, bigint[]) FROM PUBLIC, anon, authenticated;
REVOKE EXECUTE ON FUNCTION public.gpr_semantic_lines(extensions.vector, bigint[], integer) FROM PUBLIC, anon, authenticated;
REVOKE EXECUTE ON FUNCTION public.gpr_capability_hits(extensions.vector, text, bigint[]) FROM PUBLIC, anon, authenticated;
