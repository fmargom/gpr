-- =============================================================================
-- stats.sql — Estadísticas de universidades y grupos (SCRUM-111). Idempotente.
--
-- Las usan /universities, /universities/{code}/stats y /compare (FastAPI, rol postgres).
-- Solo cuentan grupos activos y no duplicados (duplicate_of IS NULL).
-- No se exponen por la Data API de Supabase.
--
-- Uso:  psql "$DATABASE_URL" -v ON_ERROR_STOP=1 -f db/stats.sql
-- =============================================================================

SET client_min_messages = warning;
SET search_path = public, extensions;

-- KPIs por grupo (activo y no duplicado)
CREATE OR REPLACE VIEW public.gpr_group_stats WITH (security_invoker = true) AS
SELECT g.id AS group_id,
       g.university_id,
       (SELECT count(*) FROM research_line l WHERE l.group_id = g.id)                       AS lines,
       (SELECT count(*) FROM group_researcher gr WHERE gr.group_id = g.id)                  AS researchers,
       (SELECT count(*) FROM group_publication gp WHERE gp.group_id = g.id)                 AS publications,
       (SELECT count(*) FROM group_project gj WHERE gj.group_id = g.id)                     AS projects
FROM research_group g
WHERE g.active AND g.duplicate_of IS NULL;

-- KPIs por universidad: investigadores, publicaciones y proyectos se cuentan sin repetir entre grupos.
CREATE OR REPLACE VIEW public.gpr_university_stats WITH (security_invoker = true) AS
SELECT u.id AS university_id,
       u.code,
       (SELECT count(*) FROM research_group g
         WHERE g.university_id = u.id AND g.active AND g.duplicate_of IS NULL)              AS groups,
       (SELECT count(*) FROM research_line l JOIN research_group g ON g.id = l.group_id
         WHERE g.university_id = u.id AND g.active AND g.duplicate_of IS NULL)              AS lines,
       (SELECT count(DISTINCT gr.researcher_id) FROM group_researcher gr
          JOIN research_group g ON g.id = gr.group_id
         WHERE g.university_id = u.id AND g.active AND g.duplicate_of IS NULL)              AS researchers,
       (SELECT count(DISTINCT gp.publication_id) FROM group_publication gp
          JOIN research_group g ON g.id = gp.group_id
         WHERE g.university_id = u.id AND g.active AND g.duplicate_of IS NULL)              AS publications,
       (SELECT count(DISTINCT gj.project_id) FROM group_project gj
          JOIN research_group g ON g.id = gj.group_id
         WHERE g.university_id = u.id AND g.active AND g.duplicate_of IS NULL)              AS projects
FROM university u;

-- Recuento de ODS (1..17) de las líneas de un conjunto de grupos
CREATE OR REPLACE FUNCTION public.gpr_sdg_counts(p_group_ids bigint[])
RETURNS TABLE (sdg smallint, count bigint)
LANGUAGE sql STABLE
SET search_path = public, extensions
AS $$
    SELECT s.sdg, count(*)
    FROM research_line l, unnest(l.sdg) AS s(sdg)
    WHERE l.group_id = ANY (p_group_ids) AND s.sdg BETWEEN 1 AND 17
    GROUP BY s.sdg
    ORDER BY count(*) DESC, s.sdg
$$;

REVOKE ALL ON public.gpr_group_stats, public.gpr_university_stats FROM PUBLIC, anon, authenticated;
REVOKE EXECUTE ON FUNCTION public.gpr_sdg_counts(bigint[]) FROM PUBLIC, anon, authenticated;
