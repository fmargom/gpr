# Requiere DATABASE_URL, p.ej.:
#   export DATABASE_URL=postgresql://postgres:postgres@localhost:5432/gpr
PSQL = psql "$(DATABASE_URL)" -v ON_ERROR_STOP=1 -q
SCHEMA ?= db/create_schema.sql
SEARCH_SQL ?= db/search.sql

.PHONY: db-schema db-seed db-unseed db-check

db-schema:  ## Crea/actualiza el esquema y las funciones de búsqueda (idempotente)
	$(PSQL) -f $(SCHEMA)
	$(PSQL) -f $(SEARCH_SQL)
	$(PSQL) -f db/rls.sql
	$(PSQL) -f db/stats.sql

db-seed: db-schema  ## Carga los datos sintéticos (idempotente)
	$(PSQL) -f db/seed.sql
	@$(MAKE) --no-print-directory db-check

db-unseed:  ## Borra solo los datos sintéticos
	$(PSQL) -f db/unseed.sql

db-check:  ## Muestra el recuento de filas por tabla
	@$(PSQL) -c "SELECT (SELECT count(*) FROM university) AS universidades, (SELECT count(*) FROM research_group) AS grupos, (SELECT count(*) FROM research_line) AS lineas, (SELECT count(*) FROM researcher) AS investigadores, (SELECT count(*) FROM group_researcher) AS pertenencias"

.PHONY: eval
eval:  ## Benchmark de búsqueda: Precision@5, Precision@10 y MRR (SCRUM-75/76)
	uv run python -m evaluation.run --database-url "$(DATABASE_URL)"

.PHONY: data-enrich eval-all
data-enrich:  ## Tras cargar el dataset: marca duplicados, calcula embeddings y clasifica por ODS (Sprint 2)
	uv run python -m pipeline.dedupe --database-url "$(DATABASE_URL)" --apply
	uv run python -m pipeline.embed --database-url "$(DATABASE_URL)"
	uv run python -m pipeline.sdg --database-url "$(DATABASE_URL)" --apply --evaluate

eval-all:  ## Evaluación final: P@k, MRR, NDCG, trazabilidad, cobertura y duplicados; ARGS="--check-urls --out ..." (SCRUM-78/123)
	uv run python -m evaluation.final --database-url "$(DATABASE_URL)" $(ARGS)

.PHONY: data-refresh
DATE ?= $(shell date +%F)
data-refresh:  ## Pipeline completo a Supabase con el contrato común: scrape -> calidad -> dataset -> carga -> enriquecer
	uv run python -m pipeline.scrape --date $(DATE)
	uv run python -m pipeline.quality --date $(DATE)
	uv run python -m pipeline.build_dataset --date $(DATE)
	uv run python -m pipeline.load --date $(DATE) --database-url "$(DATABASE_URL)"
	@$(MAKE) --no-print-directory data-enrich db-check

.PHONY: data-openalex
data-openalex:  ## Publicaciones OpenAlex (últimos 5 años) -> CSV del dataset -> carga idempotente (SCRUM-104)
	uv run python -m pipeline.enrich_openalex $(if $(DATE),--date $(DATE)) $(if $(UNIVERSITIES),--universities $(UNIVERSITIES)) $(if $(LIMIT),--limit $(LIMIT))
	uv run python -m pipeline.load_publications $(if $(DATE),--date $(DATE)) --database-url "$(DATABASE_URL)"

.PHONY: data-opportunities
data-opportunities:  ## Oportunidades AEI + BDNS -> data/cache/opportunities -> upsert por (source, url) (SCRUM-107)
	uv run python -m pipeline.opportunities.aei $(if $(PAGES),--pages $(PAGES))
	uv run python -m pipeline.opportunities.bdns $(if $(DAYS),--days $(DAYS))
	uv run python -m pipeline.opportunities.load --database-url "$(DATABASE_URL)"
	uv run python -m pipeline.opportunities.affinity --database-url "$(DATABASE_URL)"

.PHONY: data-cordis
data-cordis:  ## Proyectos CORDIS (Horizon Europe + H2020) -> CSV del dataset -> carga idempotente (SCRUM-105)
	uv run python -m pipeline.enrich_cordis $(if $(DATE),--date $(DATE)) $(if $(UNIVERSITIES),--universities $(UNIVERSITIES))
	uv run python -m pipeline.cordis_load $(if $(DATE),--date $(DATE)) --database-url "$(DATABASE_URL)"

.PHONY: etl
etl:  ## ETL programado (SCRUM-113): todas las etapas; ARGS="--only opportunities" o "--skip scrape" (docs/desarrollo/etl.md)
	uv run python -m pipeline.etl $(if $(DATE),--date $(DATE)) $(ARGS)

.PHONY: data-units
data-units:  ## Jerarquía de unidades desde organigramas oficiales -> data/units/*.csv (+ informe si hay DATABASE_URL) (SCRUM-137)
	uv run python -m pipeline.units $(if $(UNIVERSITIES),--only $(UNIVERSITIES))
	$(if $(DATABASE_URL),uv run python -m pipeline.units --report --database-url "$(DATABASE_URL)")
