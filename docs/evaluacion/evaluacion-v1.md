# Evaluación v1.0-gpr (SCRUM-123, SCRUM-50)

Ejecutada el **2026-11-24** con `make eval` y `make eval-all` contra la BD de Supabase `gpr` (solo lectura) con los
datos reales completos: **1.967 grupos de 10 universidades**, 13.528 investigadores, 70.613 publicaciones OpenAlex y
212 oportunidades. Interpretaciones del LLM fijadas (`evaluation/interpretations.json`), sin `--check-urls`.
Pesos del ranking: **`w-2026.11-v7`** (recalibrados en esta tarea; la versión anterior era `w-2026.11-v6`).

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

Relevancia ≥ 1 salvo la última columna. Pesos `w-2026.11-v7`.

| Sistema | P@5 | P@10 | MRR | NDCG@5 | NDCG@10 | MRR (=2) |
|---|---|---|---|---|---|---|
| Léxica | 0.125 | 0.113 | 0.438 | 0.166 | 0.222 | 0.263 |
| Semántica | 0.175 | 0.113 | 0.343 | 0.162 | 0.166 | 0.220 |
| Híbrida (sin LLM) | 0.125 | 0.125 | 0.296 | 0.127 | 0.204 | 0.266 |
| Conceptos (Sprint 1) | 0.325 | 0.275 | 0.648 | 0.399 | 0.492 | 0.574 |
| **Recomendador del asistente** | **0.300** | **0.212** | **0.597** | **0.382** | **0.450** | **0.563** |

Referencia anterior (dataset 2026-11-07, 3 universidades, [evaluacion-final-2026-11-16.md](evaluacion-final-2026-11-16.md)):
recomendador P@5 0,575 · P@10 0,388 · MRR 0,938. **La caída no es una regresión del ranking**: el benchmark se juzgó
sobre UPV, UV y UC3M y ahora compiten 1.967 grupos de 10 universidades. Los grupos de UBU, ULE, UAH, UPM, UGR, UA o
UNIRIOJA que aparecen arriba (p. ej. *Metaheurísticos* o *Electrónica para Sistemas Energéticos*) no tienen juicio y
cuentan como fallo aunque sean pertinentes. Por eso se mide también el ranking **restringido a las universidades
juzgadas** (se quitan los grupos de las otras 7 y se recalculan las métricas), la comparación justa con la referencia.

### 1.1 Recalibración de pesos: `w-2026.11-v6` → `w-2026.11-v7`

| Sistema | Vista | Pesos | P@5 | P@10 | MRR | NDCG@5 | NDCG@10 |
|---|---|---|---|---|---|---|---|
| Recomendador | todas las universidades | v6 | 0.225 | 0.163 | 0.503 | 0.309 | 0.343 |
| Recomendador | todas las universidades | **v7** | **0.300** | **0.212** | **0.597** | **0.382** | **0.450** |
| Recomendador | solo UPV/UV/UC3M (juzgadas) | v6 | 0.525 | 0.388 | 0.896 | 0.635 | 0.738 |
| Recomendador | solo UPV/UV/UC3M (juzgadas) | **v7** | 0.525 | 0.375 | **0.906** | **0.683** | **0.764** |
| Híbrida (sin LLM) | todas las universidades | v6 | 0.050 | 0.062 | 0.114 | 0.043 | 0.080 |
| Híbrida (sin LLM) | todas las universidades | **v7** | **0.125** | **0.125** | **0.296** | **0.127** | **0.204** |
| Híbrida (sin LLM) | solo UPV/UV/UC3M (juzgadas) | v6 | 0.525 | 0.312 | 0.792 | 0.564 | 0.586 |
| Híbrida (sin LLM) | solo UPV/UV/UC3M (juzgadas) | **v7** | 0.500 | 0.312 | **0.844** | 0.529 | 0.576 |

| Peso | v6 | v7 | Motivo |
|---|---|---|---|
| `semantic` | 0,39394125 | 0,383175 | Se mantiene semántica : léxica = 3 : 2 (1 : 1 o 2 : 1 no mejoran en la vista juzgada) |
| `lexical` | 0,2626275 | 0,25545 | Ídem |
| `skills` | 0,13131375 | 0,127725 | Reescalado (el benchmark no trae skills) |
| `location` | 0,0875425 | 0,08515 | Reescalado (el benchmark no trae ubicación) |
| `activity` | 0,046075 | **0,02** | Con las publicaciones reales favorecía a grupos muy activos pero poco afines (Q1–Q3) |
| `capability_match` | 0,05 | **0,10** | Mejora NDCG en las dos vistas; solo puntúa si el grupo tiene capacidades |
| `opportunity_available` | 0,0285 | 0,0285 | Sin efecto medible (aún no hay enlaces oportunidad–grupo en Prod) |
| `structure_factor` | 0,85 | **0,9** | Penalización algo más suave a institutos y departamentos (SCRUM-109) |

Cómo se eligió: se capturaron una vez los componentes de los 150 primeros candidatos de cada consulta y se
re-puntuaron offline 768 combinaciones (semántica 0,30–0,50 × léxica 0,20–0,35 × actividad 0–0,12 × capacidades
0–0,10 × oportunidades 0/0,0285 × factor 0,8–1,0); la réplica offline de v6 coincide exactamente con `eval-all`. Se
descartó la combinación con mejor métrica bruta (factor 1,0 y actividad 0) porque su ganancia viene casi entera de
subir institutos de la UPV, que son justo los grupos juzgados: es sobreajuste al sesgo del benchmark y deshace
SCRUM-109. v7 cambia solo tres parámetros y mejora o iguala MRR y NDCG en casi todas las vistas; las bajadas (P@10
juzgada del recomendador y P@5/NDCG juzgados de la híbrida) son un grupo en una consulta. Con 8 consultas, cualquier
diferencia < 0,05 está dentro del ruido.

### 1.2 Umbral de afinidad oportunidad–grupo (SCRUM-108)

`pipeline/opportunities/affinity.py::MIN_SCORE` pasa de 0,80 a **0,84**. Medido en memoria (sin escribir en la BD)
con las 212 oportunidades reales y los 1.958 grupos activos: la mediana del coseno E5 de *cualquier* par
oportunidad–grupo es 0,805 y el p95 0,836, así que 0,80 no filtraba nada.

| Umbral | Enlaces top-5 | Oportunidades con algún grupo |
|---|---|---|
| 0,80 | 1.060 | 212 de 212 |
| 0,83 | 1.050 | 212 de 212 |
| **0,84** | **979** | **206 de 212** |
| 0,85 | 705 | 178 de 212 |

0,84 queda por encima del p95 del ruido y conserva el 92 % de los enlaces. Falta ejecutar
`make data-opportunities` en Prod (hoy `opportunity.embedding` está vacío y `opportunity_group` no tiene filas).

## 2. Trazabilidad

| Comprobación | Resultado |
|---|---|
| Recomendaciones con fuente oficial `https` | 40 de 40 (100 %) |
| Recomendaciones con evidencia (líneas) | 39 de 40 (98 %) |
| Score desglosado coherente | 40 de 40 (100 %) |
| URLs oficiales válidas (`--check-urls`) | No medido en esta ejecución |

## 3. Cobertura por universidad

| Universidad | Grupos | Con líneas | Con investigadores | Marcados duplicados |
|---|---|---|---|---|
| UPV | 67 | 67 (100 %) | 65 (97 %) | 0 |
| UV | 451 | 449 (100 %) | 436 (97 %) | 0 |
| UC3M | 136 | 132 (97 %) | 136 (100 %) | 0 |
| UA | 235 | 233 (99 %) | 235 (100 %) | 0 |
| UPM | 265 | 238 (90 %) | 235 (89 %) | 8 (3 %) |
| UGR | 328 | 267 (81 %) | 0 (0 %) | 1 (0 %) |
| UNIRIOJA | 75 | 75 (100 %) | 75 (100 %) | 0 |
| UAH | 187 | 187 (100 %) | 186 (99 %) | 0 |
| ULE | 112 | 111 (99 %) | 110 (98 %) | 0 |
| UBU | 111 | 107 (96 %) | 111 (100 %) | 0 |
| **Total** | **1.967** | **1.866 (95 %)** | **1.589 (81 %)** | **9 (0 %)** |

Investigadores: 13.528 · con algún grupo: 100 % · marcados duplicados: 10 (0 %).

## 4. Duplicados

| Comprobación | Resultado |
|---|---|
| Grupos repetidos dentro de un mismo top-5 | 0 |
| Grupos del catálogo marcados `duplicate_of` | 9 de 1.967 (0 %) |
| Investigadores marcados `duplicate_of` | 10 de 13.528 (0 %) |

## 5. Lectura de resultados

- **Qué sistema gana.** Con el catálogo completo, los dos sistemas con LLM (conceptos y recomendador) duplican a la
  búsqueda léxica, semántica o híbrida. Conceptos queda algo por encima en la vista «todas», pero el recomendador
  aporta score desglosado, evidencia y trazabilidad al 100 %, y en la vista juzgada llega a MRR 0,906.
- **Dónde falla.** Q3 (visión + agricultura): el 1.er relevante juzgado está en el puesto 9 (25 con v6). En Q2, Q5 y
  Q8 el top-5 lo ocupan grupos pertinentes de universidades sin juicio (UBU, UGR, UPM, ULE).
- **Limitaciones.**
  - El benchmark (8 consultas, 32 grupos juzgados de UPV/UV/UC3M, dataset 2026-11-07) es pequeño y está sesgado a 3
    universidades: hay que ampliarlo con juicios de las 7 nuevas antes de volver a recalibrar.
  - **UPV y UGR sin investigadores nominales completos**: UGR no publica miembros (0 % de grupos con investigadores)
    y la UPV se cargó como 67 institutos/departamentos con plantillas incompletas.
  - **Match OpenAlex del 49 %**: solo la mitad de los investigadores se emparejan con un autor de OpenAlex, así que
    `activity` infravalora a grupos con nombres ambiguos o sin ORCID; por eso su peso baja a 0,02.
  - `opportunity_available` no se ha podido medir: no hay enlaces oportunidad–grupo en Prod hasta ejecutar
    `make data-opportunities` con el nuevo umbral.
  - Ver también [../limitaciones.md](../limitaciones.md).
