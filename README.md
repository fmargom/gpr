# GPR — Descubrimiento de grupos y líneas de investigación

MVP para descubrir grupos y líneas de investigación de 3 universidades (UPV, UV, UC3M), con búsqueda léxica y semántica, recomendación explicable y asistente conversacional.

Jira: proyecto **SCRUM** · <https://fmargom.atlassian.net/jira/software/projects/SCRUM/boards/1/backlog>

## Estructura

```
db/
  create_schema.sql   Esquema MVP idempotente (PostgreSQL + pgvector)      SCRUM-28
  seed.sql            Datos sintéticos: 3 universidades, 10 grupos, 30 líneas SCRUM-29
  unseed.sql          Borra solo los datos sintéticos
docs/
  fuentes/            Fichas de las 3 fuentes de datos                     SCRUM-22, 23, 25
  modelo-datos/       Modelo de datos, diagrama ER, multigrupo y nulos     SCRUM-26, 27
  gestion/            Registro de riesgos y decisiones                     SCRUM-18
Makefile
```

## Base de datos

Requisitos: `psql` y una base PostgreSQL ≥ 13 con las extensiones **pgvector** (≥ 0.5, para HNSW) y **unaccent**. Supabase incluye las dos.

```bash
export DATABASE_URL=postgresql://usuario:clave@host:5432/basedatos

make db-schema   # crea/actualiza el esquema (se puede repetir)
make db-seed     # esquema + datos sintéticos + recuento de filas (se puede repetir)
make db-unseed   # elimina solo los datos sintéticos (external_id 'SEED-%')
```

En local con macOS/Homebrew: `brew install pgvector` (para la versión de PostgreSQL instalada).
