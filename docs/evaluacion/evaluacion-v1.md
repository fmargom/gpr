# Evaluación v1.0-gpr — plantilla (SCRUM-123)

> **Pendiente de rellenar.** Esta plantilla recoge las tablas que pide la *Definition of Done* para la release
> v1.0-gpr. Se rellena ejecutando la evaluación contra la BD de Supabase (solo lectura) y pegando el informe que
> genera; no se ha ejecutado todavía contra Prod porque hace falta `DATABASE_URL`.

## Cómo generarla

Requisitos: `uv sync`, modelo de embeddings descargado (`uv run python -m backend.app.embeddings --download fp32`),
`DATABASE_URL` de Supabase (pooler) y, opcionalmente, `GEMINI_API_KEY` (si falta se usan las interpretaciones
guardadas en `evaluation/interpretations.json`).

```bash
# Informe completo sin comprobar URLs (rápido, ~2 min)
make eval-all DATABASE_URL=postgresql://... ARGS="--out docs/evaluacion/evaluacion-v1.md"

# Con % de URLs oficiales válidas: HEAD (GET si el servidor no admite HEAD), timeout 10 s,
# ≥ 1 s entre peticiones al mismo host y caché de 7 días en data/cache/url_check.json.
# Comprueba las URLs del top-5 + 200 URLs aleatorias (semilla fija) del catálogo: ~5–10 min.
make eval-all DATABASE_URL=postgresql://... ARGS="--check-urls --url-sample 200 --out docs/evaluacion/evaluacion-v1.md"
```

La evaluación solo lee de la BD. El código está en `evaluation/final.py` (informe), `evaluation/metrics.py`
(P@k, MRR, NDCG@k) y `evaluation/urls.py` (comprobación de URLs); los tests, con datos sintéticos, en
`tests/test_evaluation_v1.py`. La métrica de alucinaciones del asistente se genera aparte con
`uv run python -m evaluation.hallucination` ([resultados previos](alucinaciones-2026-11-15.md)).

## Definiciones

| Métrica | Definición |
|---|---|
| P@k | Fracción de los k primeros grupos que están en los juicios del benchmark (huecos = fallo) |
| MRR | Media de 1/posición del primer grupo relevante |
| NDCG@k | DCG@k / DCG ideal, con ganancia 2^grado − 1 (grado 1 = relevante, 2 = muy relevante) y descuento log2(pos + 1) |
| Cobertura de líneas | % de grupos (sin `SEED-`) con al menos una línea no vacía (`quality_flags` sin `empty`) |
| Cobertura de investigadores | % de grupos con al menos un investigador vinculado; y % de investigadores con algún grupo |
| URLs oficiales válidas | % de URLs que responden 2xx/3xx tras redirecciones (top-5 + muestra del catálogo) |
| Duplicados | Repetidos dentro de un top-5 (id, nombre normalizado o `duplicate_of`) y % del catálogo marcado `duplicate_of` |

## 1. Calidad del ranking (benchmark `evaluation/benchmark.json`)

| Sistema | P@5 | P@10 | MRR | NDCG@5 | NDCG@10 |
|---|---|---|---|---|---|
| Léxica | | | | | |
| Semántica | | | | | |
| Híbrida (sin LLM) | | | | | |
| Conceptos (Sprint 1) | | | | | |
| **Recomendador del asistente** | | | | | |

Referencia anterior (dataset 2026-11-07, 3 universidades): [evaluacion-final-2026-11-16.md](evaluacion-final-2026-11-16.md).

## 2. Trazabilidad

| Comprobación | Resultado |
|---|---|
| Recomendaciones con fuente oficial `https` | |
| Recomendaciones con evidencia (líneas) | |
| Score desglosado coherente | |
| URLs oficiales válidas (`--check-urls`) | |

## 3. Cobertura por universidad

| Universidad | Grupos | Con líneas | Con investigadores | Marcados duplicados |
|---|---|---|---|---|
| UPV | | | | |
| UV | | | | |
| UC3M | | | | |
| UA | | | | |
| UPM | | | | |
| UGR | | | | |
| UNIRIOJA | | | | |
| UAH | | | | |
| ULE | | | | |
| UBU | | | | |
| **Total** | | | | |

Investigadores: ___ · con algún grupo: ___ % · marcados duplicados: ___ %.

## 4. Duplicados

| Comprobación | Resultado |
|---|---|
| Grupos repetidos dentro de un mismo top-5 | |
| Grupos del catálogo marcados `duplicate_of` | |
| Investigadores marcados `duplicate_of` | |

## 5. Lectura de resultados

_Rellenar: qué sistema gana, en qué consultas falla el recomendador, qué universidades tienen peor cobertura y por
qué (ver [../limitaciones.md](../limitaciones.md))._
