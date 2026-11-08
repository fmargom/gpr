-- =============================================================================
-- search.sql — Búsqueda léxica multicampo (SCRUM-41) y filtros (SCRUM-42)
--
-- Idempotente. Se ejecuta después de create_schema.sql (make db-schema lo hace).
--
--   SELECT * FROM search_lexical('visión por computador', NULL, ARRAY['Valencia'], 10, 0);
--   SELECT * FROM search_lexical('agua', p_group_types => ARRAY['institute']);
--
-- Diseño:
-- * El resultado es el GRUPO (unidad que se recomienda), con evidencia: qué campos
--   coinciden y las líneas que mejor casan.
-- * Consulta: palabras sin acentos, sin stopwords es/ca/en, unidas con OR y con
--   prefijo (:*) en palabras de 4+ letras ("material" encuentra "materiales").
-- * Score = rank del grupo + 0.8 x mejor rank de línea + 0.02 x nº líneas que casan (máx. 10).
--   Pesos de campo (search_tsv): A = nombre/acrónimo, B = descripción, C = área/categoría.
-- * Filtros por universidad (códigos), ciudad y tipo de grupo (SCRUM-64), combinables con la búsqueda
--   semántica (search_semantic, que usa los mismos filtros).
-- =============================================================================

SET client_min_messages = warning;
SET search_path = public, extensions;

CREATE OR REPLACE FUNCTION public.gpr_stopwords() RETURNS text[]
LANGUAGE sql IMMUTABLE PARALLEL SAFE
SET search_path = public, extensions
AS $$
  SELECT ARRAY[
    -- es
    'de','la','el','en','y','a','los','las','del','al','un','una','unos','unas','por','para','con','sin','sobre',
    'que','se','su','sus','lo','como','mas','o','u','e','es','son','entre','desde','hasta','este','esta','estos',
    'estas','ese','esa','muy','tambien','cual','donde','quiero','busco','grupo','grupos','linea','lineas',
    'investigacion','investigar','trabajar','trabajo','sobre',
    -- ca
    'i','les','els','dels','per','amb','una','uns','unes','al','als','que','com','mes','son','pel','pels',
    'grup','grups','linia','linies','investigacio',
    -- en
    'the','of','and','in','on','for','to','with','by','an','or','from','at','as','is','are','be','this','that',
    'research','group','groups','line','lines'
  ]::text[]
$$;

-- Texto libre -> tsquery OR con prefijos. NULL si no queda ninguna palabra útil.
CREATE OR REPLACE FUNCTION public.gpr_tsquery(q text) RETURNS tsquery
LANGUAGE sql IMMUTABLE PARALLEL SAFE
SET search_path = public, extensions
AS $$
  SELECT CASE WHEN count(*) = 0 THEN NULL ELSE
    string_agg(quote_literal(w) || CASE WHEN length(w) >= 4 THEN ':*' ELSE '' END, ' | ')::tsquery
  END
  FROM (
    SELECT DISTINCT w
    FROM regexp_split_to_table(lower(public.f_unaccent(coalesce(q, ''))), '[^a-z0-9]+') AS w
    WHERE length(w) >= 2 AND NOT (w = ANY (public.gpr_stopwords()))
  ) words
$$;

-- Grupos que pasan los filtros. NULL o array vacío = sin filtro. Ciudad sin acentos ni mayúsculas.
CREATE OR REPLACE FUNCTION public.gpr_filtered_groups(p_universities text[], p_cities text[])
RETURNS TABLE (group_id bigint)
LANGUAGE sql STABLE
SET search_path = public, extensions
AS $$
  SELECT g.id
  FROM research_group g JOIN university u ON u.id = g.university_id
  WHERE (coalesce(cardinality(p_universities), 0) = 0 OR upper(u.code) = ANY (
           SELECT upper(x) FROM unnest(p_universities) x))
    AND (coalesce(cardinality(p_cities), 0) = 0 OR lower(public.f_unaccent(u.city)) = ANY (
           SELECT lower(public.f_unaccent(x)) FROM unnest(p_cities) x))
$$;

DROP FUNCTION IF EXISTS public.search_lexical(text, text[], text[], integer, integer);
DROP FUNCTION IF EXISTS public.search_lexical(text, text[], text[], integer, integer, text[]);
CREATE FUNCTION public.search_lexical(
    q              text,
    p_universities text[]  DEFAULT NULL,
    p_cities       text[]  DEFAULT NULL,
    p_limit        integer DEFAULT 20,
    p_offset       integer DEFAULT 0,
    p_group_types  text[]  DEFAULT NULL   -- SCRUM-64: tipo de resultado (group/institute/department/centre/other)
) RETURNS TABLE (
    group_id        bigint,
    group_name      text,
    acronym         text,
    group_type      text,
    university_code text,
    university_name text,
    city            text,
    official_url    text,
    score           real,
    matched_fields  text[],
    matched_lines   jsonb,
    total_count     bigint
)
LANGUAGE sql STABLE
SET search_path = public, extensions
AS $$
  WITH query AS (SELECT public.gpr_tsquery(q) AS tsq),
  allowed AS (
    SELECT f.group_id FROM public.gpr_filtered_groups(p_universities, p_cities) f
    JOIN research_group g ON g.id = f.group_id
    WHERE coalesce(cardinality(p_group_types), 0) = 0 OR g.group_type = ANY (p_group_types)
  ),
  line_hits AS (
    SELECT l.group_id, l.id, l.name,
           ts_rank(l.search_tsv, query.tsq) AS rank,
           to_tsvector('simple', public.f_unaccent(l.name)) @@ query.tsq AS in_name,
           to_tsvector('simple', public.f_unaccent(coalesce(l.description, ''))) @@ query.tsq AS in_desc
    FROM research_line l, query
    WHERE query.tsq IS NOT NULL
      AND l.search_tsv @@ query.tsq
      AND l.group_id IN (SELECT group_id FROM allowed)
  ),
  line_agg AS (
    SELECT group_id,
           max(rank) AS best_rank,
           count(*) AS n_lines,
           bool_or(in_name) AS any_line_name,
           bool_or(in_desc) AS any_line_desc,
           (jsonb_agg(jsonb_build_object('line_id', id, 'name', name, 'score', round(rank::numeric, 4))
                      ORDER BY rank DESC) -> 0) AS top1,
           jsonb_path_query_array(
             jsonb_agg(jsonb_build_object('line_id', id, 'name', name, 'score', round(rank::numeric, 4))
                       ORDER BY rank DESC), '$[0 to 2]') AS top_lines
    FROM line_hits GROUP BY group_id
  ),
  group_hits AS (
    SELECT g.id AS group_id, ts_rank(g.search_tsv, query.tsq) AS rank
    FROM research_group g, query
    WHERE query.tsq IS NOT NULL
      AND g.search_tsv @@ query.tsq
      AND g.id IN (SELECT group_id FROM allowed)
  ),
  scored AS (
    SELECT coalesce(gh.group_id, la.group_id) AS group_id,
           (coalesce(gh.rank, 0) + 0.8 * coalesce(la.best_rank, 0)
             + 0.02 * least(coalesce(la.n_lines, 0), 10))::real AS score,
           la.top_lines,
           coalesce(la.any_line_name, false) AS any_line_name,
           coalesce(la.any_line_desc, false) AS any_line_desc
    FROM group_hits gh FULL JOIN line_agg la ON la.group_id = gh.group_id
  )
  SELECT g.id, g.name, g.acronym, g.group_type, u.code, u.name, u.city, g.official_url, s.score,
         array_remove(ARRAY[
           CASE WHEN to_tsvector('simple', public.f_unaccent(g.name || ' ' || coalesce(g.acronym, '')))
                     @@ (SELECT tsq FROM query) THEN 'group.name' END,
           CASE WHEN to_tsvector('simple', public.f_unaccent(coalesce(g.description, '')))
                     @@ (SELECT tsq FROM query) THEN 'group.description' END,
           CASE WHEN to_tsvector('simple', public.f_unaccent(coalesce(g.area, '')))
                     @@ (SELECT tsq FROM query) THEN 'group.area' END,
           CASE WHEN s.any_line_name THEN 'line.name' END,
           CASE WHEN s.any_line_desc THEN 'line.description' END
         ], NULL) AS matched_fields,
         coalesce(s.top_lines, '[]'::jsonb) AS matched_lines,
         count(*) OVER () AS total_count
  FROM scored s
  JOIN research_group g ON g.id = s.group_id
  JOIN university u ON u.id = g.university_id
  ORDER BY s.score DESC, g.name
  LIMIT greatest(1, least(coalesce(p_limit, 20), 100)) OFFSET greatest(0, coalesce(p_offset, 0))
$$;

-- Búsqueda semántica con los MISMOS filtros (SCRUM-42). Necesita embeddings (SCRUM-44);
-- mientras sean NULL no devuelve filas. Distancia coseno: score = 1 - distancia.
DROP FUNCTION IF EXISTS public.search_semantic(vector, text[], text[], integer);
CREATE FUNCTION public.search_semantic(
    query_embedding vector,
    p_universities  text[]  DEFAULT NULL,
    p_cities        text[]  DEFAULT NULL,
    p_limit         integer DEFAULT 20
) RETURNS TABLE (line_id bigint, group_id bigint, line_name text, score real)
LANGUAGE sql STABLE
SET search_path = public, extensions  -- el operador <=> vive en el esquema de pgvector
AS $$
  SELECT l.id, l.group_id, l.name, (1 - (l.embedding <=> query_embedding))::real
  FROM research_line l
  WHERE l.embedding IS NOT NULL
    AND l.group_id IN (SELECT group_id FROM public.gpr_filtered_groups(p_universities, p_cities))
  ORDER BY l.embedding <=> query_embedding
  LIMIT greatest(1, least(coalesce(p_limit, 20), 100))
$$;
