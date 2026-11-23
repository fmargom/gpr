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
--   SCRUM-136: las keywords de la línea (keywords_tsv, peso B) también casan y puntúan; evidencia `line.keywords`
--   y, en cada línea de matched_lines, `keywords` = las que coinciden con la consulta.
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
           ts_rank(l.search_tsv || coalesce(l.keywords_tsv, ''::tsvector), query.tsq) AS rank,
           to_tsvector('simple', public.f_unaccent(l.name)) @@ query.tsq AS in_name,
           to_tsvector('simple', public.f_unaccent(coalesce(l.description, ''))) @@ query.tsq AS in_desc,
           ARRAY(SELECT k FROM unnest(l.keywords) k
                  WHERE to_tsvector('simple', public.f_unaccent(k)) @@ query.tsq) AS kws
    FROM research_line l, query
    WHERE query.tsq IS NOT NULL
      AND (l.search_tsv @@ query.tsq OR l.keywords_tsv @@ query.tsq)
      AND l.group_id IN (SELECT group_id FROM allowed)
  ),
  line_agg AS (
    SELECT group_id,
           max(rank) AS best_rank,
           count(*) AS n_lines,
           bool_or(in_name) AS any_line_name,
           bool_or(in_desc) AS any_line_desc,
           bool_or(cardinality(kws) > 0) AS any_line_kw,
           jsonb_path_query_array(
             jsonb_agg(jsonb_build_object('line_id', id, 'name', name, 'score', round(rank::numeric, 4),
                                          'keywords', to_jsonb(kws))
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
           coalesce(la.any_line_desc, false) AS any_line_desc,
           coalesce(la.any_line_kw, false) AS any_line_kw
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
           CASE WHEN s.any_line_desc THEN 'line.description' END,
           CASE WHEN s.any_line_kw THEN 'line.keywords' END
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

-- =============================================================================
-- Recomendación por conceptos (SCRUM-59, base del recomendador SCRUM-11)
--
--   SELECT * FROM search_concepts('[["ciencia de datos","data science","machine learning"],
--                                   ["aviación","aviació","aviation","tráfico aéreo","air traffic"]]');
--
-- Cada concepto es una lista de términos (sinónimos y traducciones). Un término de varias palabras
-- exige todas sus palabras en el mismo texto (AND); los términos de un concepto se unen con OR.
-- Ranking por grupo:
--   1. nº de conceptos cubiertos (en el propio grupo o en alguna de sus líneas);
--   2. co-ocurrencia: una MISMA línea (o el texto del grupo) cubre todos los conceptos;
--   3. intensidad: suma, por concepto, del mejor ts_rank del grupo o sus líneas.
-- score = conceptos + 0.5 x co-ocurrencia + 0.49 x intensidad/(1+intensidad)  (la parte entera = conceptos).
-- =============================================================================

-- Término -> tsquery con AND entre sus palabras (prefijo en palabras de 4+ letras). NULL si no queda nada.
-- Las siglas de 2 letras sueltas ("IA", "AI") se descartan: casan con demasiados textos.
CREATE OR REPLACE FUNCTION public.gpr_term_tsquery(term text) RETURNS tsquery
LANGUAGE sql IMMUTABLE PARALLEL SAFE
SET search_path = public, extensions
AS $$
  SELECT CASE WHEN count(*) = 0 THEN NULL ELSE
    string_agg(quote_literal(w) || CASE WHEN length(w) >= 4 THEN ':*' ELSE '' END, ' & ')::tsquery
  END
  FROM (
    SELECT DISTINCT w
    FROM regexp_split_to_table(lower(public.f_unaccent(coalesce(term, ''))), '[^a-z0-9]+') AS w
    WHERE length(w) >= 3 AND NOT (w = ANY (public.gpr_stopwords()))
  ) words
$$;

DROP FUNCTION IF EXISTS public.search_concepts(jsonb, text[], text[], integer, text[]);
CREATE FUNCTION public.search_concepts(
    p_concepts     jsonb,                 -- [["término", ...], ...]  (1 a 5 conceptos)
    p_universities text[]  DEFAULT NULL,
    p_cities       text[]  DEFAULT NULL,
    p_limit        integer DEFAULT 10,
    p_group_types  text[]  DEFAULT NULL
) RETURNS TABLE (
    group_id           bigint,
    group_name         text,
    acronym            text,
    group_type         text,
    university_code    text,
    university_name    text,
    city               text,
    official_url       text,
    score              real,
    concepts_matched   integer,
    cooccurrence       boolean,
    matched_fields     text[],
    matched_lines      jsonb,
    total_count        bigint
)
LANGUAGE sql STABLE
SET search_path = public, extensions
AS $$
  WITH concept AS (
    SELECT c.ord::int AS ord,
           (SELECT string_agg('(' || public.gpr_term_tsquery(t)::text || ')', ' | ')
              FROM jsonb_array_elements_text(c.terms) t
             WHERE public.gpr_term_tsquery(t) IS NOT NULL)::tsquery AS tsq
    FROM jsonb_array_elements(coalesce(p_concepts, '[]'::jsonb)) WITH ORDINALITY AS c(terms, ord)
    WHERE jsonb_typeof(c.terms) = 'array'
    LIMIT 5
  ),
  valid AS (SELECT ord, tsq FROM concept WHERE tsq IS NOT NULL),
  n AS (SELECT count(*)::int AS k FROM valid),
  any_q AS (SELECT (SELECT string_agg('(' || tsq::text || ')', ' | ') FROM valid)::tsquery AS tsq),
  allowed AS (
    SELECT f.group_id FROM public.gpr_filtered_groups(p_universities, p_cities) f
    JOIN research_group g ON g.id = f.group_id
    WHERE coalesce(cardinality(p_group_types), 0) = 0 OR g.group_type = ANY (p_group_types)
  ),
  -- Coincidencias por (línea, concepto) y por (grupo, concepto)
  line_c AS (
    SELECT l.group_id, l.id AS line_id, l.name, v.ord,
           ts_rank(l.search_tsv || coalesce(l.keywords_tsv, ''::tsvector), v.tsq) AS rank
    FROM research_line l JOIN valid v ON (l.search_tsv @@ v.tsq OR l.keywords_tsv @@ v.tsq)
    WHERE l.group_id IN (SELECT group_id FROM allowed)
  ),
  group_c AS (
    SELECT g.id AS group_id, v.ord, ts_rank(g.search_tsv, v.tsq) AS rank
    FROM research_group g JOIN valid v ON g.search_tsv @@ v.tsq
    WHERE g.id IN (SELECT group_id FROM allowed)
  ),
  per_concept AS (
    SELECT group_id, ord, max(rank) AS rank
    FROM (SELECT group_id, ord, rank FROM line_c UNION ALL SELECT group_id, ord, rank FROM group_c) x
    GROUP BY group_id, ord
  ),
  per_line AS (
    SELECT group_id, line_id, name, count(DISTINCT ord) AS k, sum(rank) AS rank
    FROM line_c GROUP BY group_id, line_id, name
  ),
  cooc AS (
    SELECT group_id FROM per_line, n WHERE per_line.k = n.k
    UNION
    SELECT group_id FROM group_c GROUP BY group_id HAVING count(DISTINCT ord) = (SELECT k FROM n)
  ),
  scored AS (
    SELECT pc.group_id,
           count(*)::int AS covered,
           sum(pc.rank) AS strength,
           (pc.group_id IN (SELECT group_id FROM cooc)) AS co
    FROM per_concept pc GROUP BY pc.group_id
  ),
  -- SCRUM-136: keywords de cada línea candidata que casan con algún concepto
  line_kw AS (
    SELECT pl.line_id,
           ARRAY(SELECT k FROM research_line rl, unnest(rl.keywords) k
                  WHERE rl.id = pl.line_id
                    AND to_tsvector('simple', public.f_unaccent(k)) @@ (SELECT tsq FROM any_q)) AS kws
    FROM per_line pl
  ),
  evidence AS (
    SELECT pl.group_id,
           jsonb_path_query_array(
             jsonb_agg(jsonb_build_object('line_id', pl.line_id, 'name', pl.name, 'score', round(pl.rank::numeric, 4),
                                          'keywords', to_jsonb(lk.kws))
                       ORDER BY pl.k DESC, pl.rank DESC), '$[0 to 2]') AS top_lines,
           bool_or(true) AS any_line,
           bool_or(cardinality(lk.kws) > 0) AS any_kw
    FROM per_line pl JOIN line_kw lk ON lk.line_id = pl.line_id
    GROUP BY pl.group_id
  )
  SELECT g.id, g.name, g.acronym, g.group_type, u.code, u.name, u.city, g.official_url,
         (s.covered + CASE WHEN s.co THEN 0.5 ELSE 0 END + 0.49 * s.strength / (1 + s.strength))::real,
         s.covered, s.co,
         array_remove(ARRAY[
           CASE WHEN to_tsvector('simple', public.f_unaccent(g.name || ' ' || coalesce(g.acronym, '')))
                     @@ (SELECT tsq FROM any_q) THEN 'group.name' END,
           CASE WHEN to_tsvector('simple', public.f_unaccent(coalesce(g.description, '')))
                     @@ (SELECT tsq FROM any_q) THEN 'group.description' END,
           CASE WHEN to_tsvector('simple', public.f_unaccent(coalesce(g.area, '')))
                     @@ (SELECT tsq FROM any_q) THEN 'group.area' END,
           CASE WHEN e.any_line THEN 'line.name' END,
           CASE WHEN e.any_kw THEN 'line.keywords' END
         ], NULL),
         coalesce(e.top_lines, '[]'::jsonb),
         count(*) OVER ()
  FROM scored s
  JOIN research_group g ON g.id = s.group_id
  JOIN university u ON u.id = g.university_id
  LEFT JOIN evidence e ON e.group_id = s.group_id
  ORDER BY s.covered DESC, s.co DESC, s.strength DESC, g.name
  LIMIT greatest(1, least(coalesce(p_limit, 10), 100))
$$;

-- =============================================================================
-- Búsqueda semántica por grupo (SCRUM-45)
--
-- El embedding de la consulta lo calcula el backend (backend/app/embeddings.py) con el mismo modelo que el
-- corpus (D-22). Similitud coseno en pgvector: 1 - (a <=> b).
--
--   score de un grupo = 0,7 x mejor línea + 0,3 x embedding del grupo
--
-- La mejor línea da precisión (una línea concreta que encaja); el embedding del grupo (nombre, área,
-- descripción y nombres de líneas) recoge consultas con dos facetas repartidas entre varias líneas.
-- Pesos elegidos con el benchmark (docs/evaluacion/comparativa-lexica-semantica.md). Con ~4.000 líneas
-- se recorre todo el corpus (búsqueda exacta, unos milisegundos): no hace falta el índice aproximado.
-- No cuentan las líneas marcadas 'empty' ni los grupos duplicados (SCRUM-39).
-- =============================================================================
DROP FUNCTION IF EXISTS public.search_semantic_groups(vector, text[], text[], integer, integer, text[], real);
DROP FUNCTION IF EXISTS public.gpr_semantic_scores(vector, bigint[]);
DROP FUNCTION IF EXISTS public.gpr_semantic_lines(vector, bigint[], integer);

-- Similitud de cada grupo (todos, o solo p_group_ids) con el vector de la consulta.
CREATE FUNCTION public.gpr_semantic_scores(query_embedding vector, p_group_ids bigint[] DEFAULT NULL)
RETURNS TABLE (group_id bigint, score real, line_score real, group_score real)
LANGUAGE sql STABLE
SET search_path = public, extensions
AS $$
  WITH line_best AS (
    SELECT l.group_id, max(1 - (l.embedding <=> query_embedding)) AS sim
    FROM research_line l
    WHERE l.embedding IS NOT NULL
      AND NOT ('empty' = ANY (l.quality_flags))
      AND (p_group_ids IS NULL OR l.group_id = ANY (p_group_ids))
    GROUP BY l.group_id
  )
  SELECT g.id,
         (0.7 * coalesce(lb.sim, 1 - (g.embedding <=> query_embedding))
          + 0.3 * (1 - (g.embedding <=> query_embedding)))::real,
         lb.sim::real,
         (1 - (g.embedding <=> query_embedding))::real
  FROM research_group g
  LEFT JOIN line_best lb ON lb.group_id = g.id
  WHERE g.embedding IS NOT NULL
    AND g.duplicate_of IS NULL
    AND (p_group_ids IS NULL OR g.id = ANY (p_group_ids))
$$;

-- Evidencia: las p_per_group líneas más parecidas de cada grupo.
CREATE FUNCTION public.gpr_semantic_lines(query_embedding vector, p_group_ids bigint[], p_per_group integer DEFAULT 3)
RETURNS TABLE (group_id bigint, line_id bigint, name text, score real)
LANGUAGE sql STABLE
SET search_path = public, extensions
AS $$
  SELECT x.group_id, x.id, x.name, x.sim::real
  FROM (
    SELECT l.group_id, l.id, l.name, 1 - (l.embedding <=> query_embedding) AS sim,
           row_number() OVER (PARTITION BY l.group_id ORDER BY l.embedding <=> query_embedding, l.id) AS rn
    FROM research_line l
    WHERE l.embedding IS NOT NULL
      AND NOT ('empty' = ANY (l.quality_flags))
      AND l.group_id = ANY (p_group_ids)
  ) x
  WHERE x.rn <= greatest(1, least(coalesce(p_per_group, 3), 10))
  ORDER BY x.group_id, x.sim DESC
$$;

-- Top-N de grupos por similitud, con los mismos filtros y la misma forma de salida que search_lexical.
CREATE FUNCTION public.search_semantic_groups(
    query_embedding vector,
    p_universities  text[]  DEFAULT NULL,
    p_cities        text[]  DEFAULT NULL,
    p_limit         integer DEFAULT 20,
    p_offset        integer DEFAULT 0,
    p_group_types   text[]  DEFAULT NULL,
    p_min_score     real    DEFAULT 0     -- umbral de similitud (0 = sin umbral)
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
    matched_lines   jsonb,
    total_count     bigint
)
LANGUAGE sql STABLE
SET search_path = public, extensions
AS $$
  WITH allowed AS (
    SELECT f.group_id FROM public.gpr_filtered_groups(p_universities, p_cities) f
    JOIN research_group g ON g.id = f.group_id
    WHERE coalesce(cardinality(p_group_types), 0) = 0 OR g.group_type = ANY (p_group_types)
  ),
  scored AS (
    SELECT s.group_id, s.score, count(*) OVER () AS total_count
    FROM public.gpr_semantic_scores(query_embedding) s
    WHERE s.group_id IN (SELECT group_id FROM allowed) AND s.score >= coalesce(p_min_score, 0)
  ),
  page AS (
    SELECT s.* FROM scored s JOIN research_group g ON g.id = s.group_id
    ORDER BY s.score DESC, g.name
    LIMIT greatest(1, least(coalesce(p_limit, 20), 1000)) OFFSET greatest(0, coalesce(p_offset, 0))
  ),
  evidence AS (
    SELECT sl.group_id,
           jsonb_agg(jsonb_build_object('line_id', sl.line_id, 'name', sl.name, 'score', round(sl.score::numeric, 4))
                     ORDER BY sl.score DESC) AS top_lines
    FROM public.gpr_semantic_lines(query_embedding, ARRAY(SELECT group_id FROM page), 3) sl
    GROUP BY sl.group_id
  )
  SELECT g.id, g.name, g.acronym, g.group_type, u.code, u.name, u.city, g.official_url, p.score,
         coalesce(e.top_lines, '[]'::jsonb), p.total_count
  FROM page p
  JOIN research_group g ON g.id = p.group_id
  JOIN university u ON u.id = g.university_id
  LEFT JOIN evidence e ON e.group_id = p.group_id
  ORDER BY p.score DESC, g.name
$$;

-- =============================================================================
-- Capacidades (SCRUM-128): coincidencia de la consulta con las capacidades, servicios y oferta
-- tecnológica de los grupos candidatos. Devuelve TODAS las capacidades de p_group_ids con su similitud
-- coseno (NULL sin vector de consulta o sin embedding) y su rank léxico (0 si no casa). El ranking toma
-- el máximo por grupo (`capability_match`) y las mejores como evidencia. Pocas filas por grupo: sin índice.
-- =============================================================================
DROP FUNCTION IF EXISTS public.gpr_capability_hits(vector, text, bigint[]);
CREATE FUNCTION public.gpr_capability_hits(query_embedding vector, q text, p_group_ids bigint[])
RETURNS TABLE (group_id bigint, capability_id bigint, name text, kind text, source_url text,
               sim real, lex_rank real)
LANGUAGE sql STABLE
SET search_path = public, extensions
AS $$
  WITH query AS (SELECT public.gpr_tsquery(q) AS tsq)
  SELECT c.group_id, c.id, c.name, c.kind, c.source_url,
         CASE WHEN query_embedding IS NULL OR c.embedding IS NULL THEN NULL
              ELSE (1 - (c.embedding <=> query_embedding)) END::real,
         CASE WHEN query.tsq IS NOT NULL AND c.search_tsv @@ query.tsq
              THEN ts_rank(c.search_tsv, query.tsq) ELSE 0 END::real
  FROM capability c, query
  WHERE c.group_id = ANY (p_group_ids)
$$;
