# Comparativa de búsqueda léxica y semántica (SCRUM-77)

Benchmark `evaluation/benchmark.json` v2026-11-08 (8 consultas, dataset 2026-11-07), ejecutado el 2026-11-15.
Informes por sistema: [léxica](resultados-lexica-2026-11-08.md) · [semántica](resultados-semantic-2026-11-15.md) ·
[híbrida](resultados-hybrid-2026-11-15.md) · [recomendador](resultados-recommender-2026-11-15.md).

```bash
uv run python -m evaluation.run --system lexical|semantic|hybrid|concepts|recommender
```

## Tabla comparativa

| Sistema | P@5 (≥1) | P@10 (≥1) | MRR (≥1) | P@5 (=2) | P@10 (=2) | MRR (=2) |
|---|---|---|---|---|---|---|
| Léxica (`search_lexical`, texto literal) | 0,375 | 0,237 | 0,766 | 0,200 | 0,129 | 0,494 |
| **Semántica** (`search_semantic_groups`) | **0,500** | **0,350** | **0,906** | 0,314 | 0,214 | 0,583 |
| Híbrida sin LLM (semántica 60 % + léxica literal 40 %) | 0,475 | 0,300 | 0,823 | 0,257 | 0,157 | 0,583 |
| Léxica con conceptos del LLM (asistente del Sprint 1) | 0,575 | 0,350 | 0,885 | 0,343 | 0,186 | 0,725 |
| **Recomendador** (conceptos del LLM + semántica) | **0,575** | **0,388** | **0,938** | **0,371** | **0,214** | **0,743** |

Lectura:

- La semántica mejora a la léxica literal en todas las métricas (+0,125 en P@5, +0,14 en MRR).
- Combinar la semántica con la léxica **literal** no ayuda: las palabras sueltas de la consulta meten ruido.
- Combinarla con la léxica **por conceptos** (sinónimos y traducciones que genera el LLM) da el mejor resultado.
  Es lo que usa el asistente. La proporción semántica : léxica = 3 : 2 se eligió con este benchmark.

## Consulta a consulta

Posición de los grupos relevantes (entre paréntesis, los que no aparecen en los 50 primeros):

| Consulta | Léxica | Semántica | Qué pasa |
|---|---|---|---|
| Q1 Data Science + aviación | ninguno (2) | 4 y 7 | Las fichas están en inglés y la consulta en castellano: la léxica no comparte ni una palabra |
| Q2 IA + energía | 1, 3, 7, 17 (1) | 1, 3, 7, 8 (1) | Empate arriba. *Energy Analytics* (grado 2) no aparece con ninguna: su ficha no dice «inteligencia artificial» ni nada cercano |
| Q3 Visión + agricultura | 8, 20, 45 (1) | 1, 3, 5, 29 | «Visión por computador» no está escrito en las líneas de inspección visual o imagen hiperespectral; la semántica las relaciona |
| Q4 PLN + derecho | 1 (2) | 1 (2) | Igual. Los dos grupos que faltan solo tocan una faceta de forma lateral |
| Q5 Ciberseguridad + redes | 1, 3 (3) | 1, 2, 5, 6, 33 | La semántica recupera *Network Technologies* y *COSEC* (inglés) |
| Q6 Optimización + logística | 1, 4, 5, 6, 9 (1) | 1, 2, 4, 8, 9, 28 | Parecidas; la léxica acierta por coincidencia literal de «logística» |
| Q7 Imagen + cáncer | 1, 3, 4, 5 (4) | 1, 3, 4, 5, 8, 19, 34 (1) | La semántica encuentra los grupos de oncología de la UV (en valenciano) |
| Q8 Satélites + incendios | 1, 3, 5 (2) | 1, 4, 5, 10, 26 | La semántica encuentra los grupos de teledetección de la UV que no escriben «satélite» |

## Errores típicos

**Búsqueda léxica**

1. **Idioma**: no relaciona «aprendizaje automático» con *machine learning* ni «aigua» con «agua». Es su fallo
   principal (Q1, Q5, Q7, Q8).
2. **Sinónimos y nivel de detalle**: «visión por computador» frente a «inspección visual» o «imagen
   hiperespectral» (Q3).
3. **Palabras frecuentes**: «aplicada», «análisis» o «datos» suben estructuras grandes de la UPV que tienen
   muchas líneas, aunque solo cubran una faceta.

**Búsqueda semántica**

1. **Una sola faceta**: sube grupos muy afines a una parte de la consulta (IA en general para Q1 y Q2) por delante
   de los que combinan las dos. La parte léxica por conceptos corrige esto al exigir que se cubran los dos.
2. **Nombres propios y siglas**: no distingue bien «GIAA» o «PRHLT»; para eso hace falta la coincidencia exacta.
   Por eso el explorador usa por defecto el modo combinado.
3. **Siempre devuelve algo**: para «astrología» también hay un «vecino más cercano». La similitud de E5 no sirve
   como umbral de «no hay resultados»; se decide con la evidencia léxica (ver `recomendador.md`).
4. **Fichas pobres**: los grupos de la UC3M no tienen descripción; una línea de tres palabras da poca señal.

## Limitaciones de la comparativa

- 8 consultas y juicios anotados por una sola persona con ayuda de Claude Code: orientativo, no concluyente.
- Los pesos se eligieron con este mismo benchmark, así que las cifras del recomendador son optimistas.
- La interpretación del LLM se fijó en `evaluation/interpretations.json` para que el resultado sea reproducible.
