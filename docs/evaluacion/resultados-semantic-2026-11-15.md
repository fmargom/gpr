# Resultados del benchmark — búsqueda semántica (embeddings + search_semantic_groups) (2026-11-15)

Benchmark `evaluation/benchmark.json` v2026-11-08 (dataset 2026-11-07), 8 consultas. Generado con `uv run python -m evaluation.run`.

## relevancia ≥ 1 (relevante o muy relevante)

**Media sobre 8 consultas:** P@5 = 0.500 · P@10 = 0.350 · MRR = 0.906

| Consulta | Tema | Relevantes | P@5 (máx.) | P@10 (máx.) | RR | 1.er relevante |
|---|---|---|---|---|---|---|
| Q1 | Data Science + aviación | 2 | 0.20 (0.40) | 0.20 (0.20) | 0.25 | 4 |
| Q2 | IA + energía | 5 | 0.40 (1.00) | 0.40 (0.50) | 1.00 | 1 |
| Q3 | Computer vision + agricultura | 4 | 0.60 (0.80) | 0.30 (0.40) | 1.00 | 1 |
| Q4 | NLP + derecho | 3 | 0.20 (0.60) | 0.10 (0.30) | 1.00 | 1 |
| Q5 | Ciberseguridad + redes | 5 | 0.60 (1.00) | 0.40 (0.50) | 1.00 | 1 |
| Q6 | Optimización + logística | 6 | 0.60 (1.00) | 0.50 (0.60) | 1.00 | 1 |
| Q7 | Imágenes + cáncer | 8 | 0.80 (1.00) | 0.50 (0.80) | 1.00 | 1 |
| Q8 | Satélites + incendios | 5 | 0.60 (1.00) | 0.40 (0.50) | 1.00 | 1 |

## relevancia = 2 (muy relevante)

**Media sobre 7 consultas:** P@5 = 0.314 · P@10 = 0.214 · MRR = 0.583

| Consulta | Tema | Relevantes | P@5 (máx.) | P@10 (máx.) | RR | 1.er relevante |
|---|---|---|---|---|---|---|
| Q1 | Data Science + aviación | 2 | 0.20 (0.40) | 0.20 (0.20) | 0.25 | 4 |
| Q2 | IA + energía | 1 | 0.00 (0.20) | 0.00 (0.10) | 0.00 | > 50 |
| Q3 | Computer vision + agricultura | 1 | 0.20 (0.20) | 0.10 (0.10) | 0.33 | 3 |
| Q4 | NLP + derecho | 0 | 0.00 (0.00) | 0.00 (0.00) | 0.00 | > 50 |
| Q5 | Ciberseguridad + redes | 3 | 0.60 (0.60) | 0.30 (0.30) | 1.00 | 1 |
| Q6 | Optimización + logística | 3 | 0.40 (0.60) | 0.30 (0.30) | 0.50 | 2 |
| Q7 | Imágenes + cáncer | 3 | 0.40 (0.60) | 0.30 (0.30) | 1.00 | 1 |
| Q8 | Satélites + incendios | 4 | 0.40 (0.80) | 0.30 (0.40) | 1.00 | 1 |

«máx.» es el techo de P@k para esa consulta: con menos de k grupos relevantes en el benchmark, P@k no puede llegar a 1.
