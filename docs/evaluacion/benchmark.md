# Benchmark de consultas y métricas (SCRUM-75, SCRUM-76)

- Juicios de relevancia: [`evaluation/benchmark.json`](../../evaluation/benchmark.json)
- Métricas y ejecución: [`evaluation/metrics.py`](../../evaluation/metrics.py), [`evaluation/run.py`](../../evaluation/run.py)
- Últimos resultados: [evaluación final](evaluacion-final-2026-11-16.md) y [comparativa léxica/semántica](comparativa-lexica-semantica.md)

```bash
uv run python -m evaluation.run                                   # usa DATABASE_URL (.env)
uv run python -m evaluation.run --out docs/evaluacion/resultados-lexica-<fecha>.md
make eval                                                         # lo mismo, con la BD de DATABASE_URL
```

## Consultas

Ocho necesidades de colaboración, cada una con una **técnica** y un **dominio de aplicación**. El texto de
la consulta está en castellano, como lo escribiría un usuario del buscador.

| Id | Tema | Consulta |
|---|---|---|
| Q1 | Data Science + aviación | ciencia de datos y aprendizaje automático para aviación y tráfico aéreo |
| Q2 | IA + energía | inteligencia artificial aplicada a la energía |
| Q3 | Computer vision + agricultura | visión por computador aplicada a la agricultura |
| Q4 | NLP + derecho | procesamiento del lenguaje natural para textos jurídicos |
| Q5 | Ciberseguridad + redes | ciberseguridad en redes de comunicaciones |
| Q6 | Optimización + logística | optimización de rutas y logística |
| Q7 | Imágenes + cáncer | análisis de imagen médica para el diagnóstico del cáncer |
| Q8 | Satélites + incendios | teledetección por satélite de incendios forestales |

## Criterio de anotación

La unidad juzgada es el **grupo** (o estructura en la UPV), identificado por `(university_code, external_id)`.
Esa clave no cambia al recargar la base de datos, a diferencia del `id` interno.

| Grado | Significado | Ejemplo |
|---|---|---|
| **2** · muy relevante | El grupo trabaja **explícitamente las dos facetas**: la técnica aplicada al dominio, en su nombre, descripción o alguna línea. | GIAA (UC3M): aprendizaje automático + línea «Air Traffic Control» para Q1 |
| **1** · relevante | **Una faceta es central** en el grupo y **la otra aparece de forma explícita**, aunque sea secundaria (una línea, la descripción). | vrAIn (UPV) para Q4: PLN como línea, y argumentación, privacidad e IA responsable cerca del ámbito jurídico |
| 0 · no relevante (no se lista) | Solo trabaja una de las facetas, o la relación es implícita o hay que suponerla. | Laboratori d'Observació de la Terra (UV) para Q8: teledetección sin mención a incendios |

Reglas:

1. Solo cuenta lo que **publica la fuente** (dataset 2026-11-07). No se usa conocimiento externo sobre el grupo.
2. En la UPV la unidad es el instituto o departamento: si una de sus líneas cumple el criterio, la estructura es relevante.
3. Un grupo solo con la faceta de dominio (p. ej., un grupo de derecho sin ninguna línea tecnológica) no es relevante.
4. Sin juicios de grado 2, la consulta no cuenta en las métricas estrictas (Q4).

### Cómo se construyó

1. **Pooling de candidatos**: para cada consulta se buscaron en el dataset completo (nombre, descripción, área,
   líneas y sus descripciones) términos de cada faceta en castellano, valenciano e inglés. Se revisaron los grupos
   que tocaban las dos facetas y los más fuertes en una de ellas.
2. **Juicio**: cada candidato se calificó leyendo el texto publicado, con el criterio de arriba. Cada juicio guarda
   en `why` la evidencia usada.
3. **Independencia**: los juicios **no** se hicieron a partir del ranking del buscador, para no sesgar la evaluación a su favor.

Anotación inicial: 2026-11-08, hecha con ayuda de Claude Code. **Pendiente de revisión por el equipo**: cualquier
cambio va en `benchmark.json`, sube `version` y se documenta en el PR.

## Métricas

Relevancia binaria con dos umbrales: **≥ 1** (lenient) y **= 2** (estricto).

- **Precision@k** = relevantes entre los k primeros / k. Si hay menos de k resultados, los huecos cuentan como fallos.
- **MRR** = media de 1 / posición del primer relevante (0 si no aparece en los 50 primeros).
- **Techo de P@k** = min(relevantes, k) / k. Con pocos grupos relevantes, P@10 no puede llegar a 1; el informe
  lo muestra junto a cada valor para interpretarlo bien.

El buscador evaluado es `search_lexical` sin filtros. El runner admite cualquier función `consulta → ranking de
claves`, de modo que la búsqueda semántica y el recomendador (Sprint 2) se evalúan con el mismo benchmark.

## Lectura de los primeros resultados (léxica, 2026-11-08)

- Con relevancia ≥ 1: **P@5 = 0,375 · P@10 = 0,237 · MRR = 0,766**. El primer resultado es relevante en 6 de 8 consultas.
- **Q1** (aviación) y el grupo de grado 2 de **Q2** (Energy Analytics) no aparecen: sus fichas están **en inglés**
  (UC3M) y la consulta en castellano no comparte palabras con ellas. Es el principal argumento para la búsqueda
  semántica multilingüe (D-12).
- **Q3** encuentra el primer relevante en la posición 8: «visión por computador» no aparece literalmente en las
  líneas de inspección visual o imagen hiperespectral.
