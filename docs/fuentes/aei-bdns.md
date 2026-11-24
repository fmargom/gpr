# AEI y BDNS — oportunidades para estudiantes e investigadores (SCRUM-107)

Análisis e implementación del 2026-11-21. Sustituye a EURAXESS (bloqueada, ver [euraxess.md](euraxess.md)) como
fuente de la tabla `opportunity`.

| | AEI | BDNS (infosubvenciones.es) |
|---|---|---|
| Conector | `pipeline/opportunities/aei.py` | `pipeline/opportunities/bdns.py` |
| `source` | `aei` | `bdns` |
| Acceso | HTML del buscador `/convocatorias/buscador-convocatorias?page=N` + ficha | API JSON pública `/bdnstrans/api/convocatorias/busqueda` + `/convocatorias?numConv=` |
| robots.txt / condiciones | Permitido (solo prohíbe `/admin`, `/search`, `/user`…) | API pública; aviso legal de reutilización; se limita el ritmo (0,5 s entre peticiones) |
| `url` (clave con `source`) | Ficha de la convocatoria en aei.gob.es | Ficha pública `.../bdnstrans/GE/es/convocatorias/<código BDNS>` |
| Plazo | `field-application-dates` (inicio más temprano, fin más tardío) | `fechaInicioSolicitud` / `fechaFinSolicitud` |
| Volumen | ~10 convocatorias/página, 54 páginas de histórico; ~7–9 relevantes en las 2 primeras | ~40 relevantes en los últimos 90 días |

## Qué se ingiere

- **AEI**: convocatorias de recursos humanos — FPI (proyectos de generación de conocimiento con formación
  predoctoral), FPU, Juan de la Cierva, Ramón y Cajal, ATRAE, Torres Quevedo, doctorados industriales. Se descartan
  proyectos, redes, plataformas, etc. (`model.is_relevant`).
- **BDNS**: búsquedas por `predoctoral`, `posdoctoral`, `doctorado`, `becas`, `prácticas`, `investigador`,
  `trabajo fin de` en los últimos N días (por defecto 120). Se exige contexto universitario/investigador en el título o
  el órgano y se excluyen convenios, transferencias, concesiones directas, becas deportivas/de transporte, movilidad
  de PDI/PTGAS, enseñanzas no universitarias… Las convocatorias cuyo órgano es la propia AEI se dejan al conector
  `aei` para no duplicar.

## Normalización (`pipeline/opportunities/model.py`)

- `type`/`level` por reglas de palabras clave sobre el título (sin acentos): prácticas → `internship`/grado;
  TFG/TFM → `scholarship`; posdoc, Juan de la Cierva, Ramón y Cajal, ATRAE → `postdoc`; predoctoral, FPI, FPU,
  doctorados industriales, tesis → `phd`/doctorado; Torres Quevedo, personal técnico, contratos → `contract`; becas →
  `scholarship`; ayudas genéricas → `grant`; resto → `other`.
- `status` calculado: `closed` si el plazo terminó, `upcoming` si aún no empieza, `open` si está en plazo. Sin
  fechas se usa el estado que publica la fuente (AEI "Abierta/Cerrada"; BDNS `abierto` o, en su defecto, abierta
  durante 60 días desde su registro).
- `organization`: AEI fija; BDNS el órgano más concreto (`nivel3` o `nivel2`). `location`: región BDNS o "España".

## Uso

```bash
uv run python -m pipeline.opportunities.aei --pages 3            # escribe data/cache/opportunities/<fecha>/aei.jsonl
uv run python -m pipeline.opportunities.bdns --days 120          # ... /bdns.jsonl
make data-opportunities DATABASE_URL=...                         # ambos + upsert por (source, url)
```

Los conectores solo hacen upsert si se les pasa `--database-url` explícito (nunca lo toman del entorno). La carga
(`pipeline.opportunities.load`) es idempotente: `INSERT … ON CONFLICT (source, url) DO UPDATE` y traza en
`source_record` (`entity_type = 'opportunity'`).

## Limitaciones

- La clasificación es por palabras clave: algunas convocatorias BDNS con títulos genéricos ("Resolución … de la
  Rectora …") pueden quedar en `other` o con un tipo aproximado.
- BDNS no da descripción libre: se usa el título de las bases reguladoras o la finalidad.
- No se enlazan aún con grupos (`opportunity_group`) ni se calculan embeddings.
