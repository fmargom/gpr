# Motor de recomendación (SCRUM-46, 47, 48, 49)

Código: [`backend/app/ranking.py`](../../backend/app/ranking.py) (variables, pesos y evidencia) y
[`backend/app/recommend.py`](../../backend/app/recommend.py) (`POST /recommend` y textos de explicación).
Lo usan `/search?mode=hybrid`, `/recommend`, `/chat` y `/report`. **El orden lo decide siempre este módulo, de forma
determinista; el LLM no ordena ni añade grupos (D-06, D-20).**

## Variables del ranking (SCRUM-46)

Solo se usan variables que existen de verdad en los datos del MVP. Todas valen entre 0 y 1.

| Variable | Qué mide | Fuente de datos | UPV | UV | UC3M |
|---|---|---|---|---|---|
| `semantic` | Similitud coseno entre el interés del usuario y las líneas y el grupo: 0,7 × mejor línea + 0,3 × grupo, reescalada de [0,78 – 0,88] a [0 – 1] | `research_line.embedding`, `research_group.embedding` (pgvector) | Sí (91 % de líneas con descripción) | Sí (100 %) | Sí, con menos texto (líneas sin descripción) |
| `lexical` | Coincidencia de los términos de la consulta en las líneas y en el grupo. Con conceptos del LLM: conceptos cubiertos, co-ocurrencia en una misma línea e intensidad (`search_concepts`). Sin LLM: `search_lexical` con saturación s / (s + 1) | `search_tsv` de líneas y grupos | Sí | Sí | Sí |
| `skills` | Media, sobre las skills del perfil (máx. 6), de cuánto aparece cada una en el grupo: 1 si el término está en una línea; si no, similitud semántica reescalada de [0,80 – 0,88] | Líneas del grupo + embeddings | Sí | Sí | Sí |
| `location` | 1 si el grupo está en una ciudad preferida; si no, 0,5 con movilidad, 0,25 si no se sabe y 0 sin movilidad | `university.city` | Valencia | Valencia | Madrid |

Variables descartadas por no estar disponibles (D-09): proyectos activos, publicaciones, financiación y
oportunidades. El tamaño del equipo no entra en el score (la UPV no publica investigadores), pero sí se muestra
como criterio del trade-off en el informe.

## Score desglosado y versión de pesos (SCRUM-47)

```
score = Σ pesoᵢ · variableᵢ / Σ pesoᵢ        (solo sobre las variables que aplican al perfil)
```

| Versión | `semantic` | `lexical` | `skills` | `location` | Notas |
|---|---|---|---|---|---|
| **`w-2026.11-v2`** | 0,45 | 0,30 | 0,15 | 0,10 | Igual que v1 y, además, institutos/departamentos/centros (`group_type != 'group'`) × 0,85 (SCRUM-109, ver más abajo) |
| `w-2026.11-v1` | 0,45 | 0,30 | 0,15 | 0,10 | Semántica : léxica = 3 : 2, la proporción con mejor P@5 y MRR en el benchmark (2026-11-15). Skills y ubicación suman el 25 %: reordenan, pero el tema manda |

- Si el perfil no trae skills o ciudad preferida, esa variable **no aplica** (`null`) y su peso se reparte entre
  las demás: sin perfil, el score es 0,6 × semántica + 0,4 × léxica.
- Cada resultado lleva `score`, `components` (valor de cada variable) y `contributions` (lo que aporta cada una;
  suman el `score`). La respuesta incluye `weights_version` y `weights`.
- Afinidad: alta ≥ 0,60 · media ≥ 0,40 · baja. Sin embeddings (modo degradado) es relativa al mejor resultado.
- Los resultados se agrupan por grupo de investigación: las líneas son evidencia, no resultados.
- Cambiar un peso obliga a subir la versión, anotarla en esta tabla y repetir `evaluation.run --system recommender`.

## Estructuras generalistas (SCRUM-109)

Institutos, departamentos y centros de la UPV agrupan decenas de líneas y casan con casi cualquier consulta (VRAIN
salía en 4 de 8 top-5 del benchmark). Su score se multiplica por `STRUCTURE_FACTOR = 0,85`:

- Las aportaciones se escalan por el mismo factor, así que **siguen sumando el score**; cada resultado lleva
  `structure_factor` (1 para un grupo, 0,85 para una estructura).
- No se excluyen: si una estructura es claramente lo más afín sigue arriba (p. ej. VRAIN en «IA + energía»).
- `explanation` lo dice: «Es un instituto, no un grupo concreto: su afinidad se rebaja…».
- Antes/después: [`docs/evaluacion/ranking-grupos-2026-11-21.md`](../evaluacion/ranking-grupos-2026-11-21.md).

## Ajuste por perfil (SCRUM-48)

El perfil **reordena, no filtra** (el filtro estricto es `university`/`city`). Ejemplo real, misma consulta
(«ciencia de datos aplicada a la aviación»):

| Perfil | Primeros resultados |
|---|---|
| Sin perfil | 1.º *Aerospace Engineering Research Group* (UC3M, Madrid), 2.º ITACA (UPV) |
| Vive en Valencia, no puede mudarse, sabe Python | Suben los institutos de la UPV; *Aerospace Engineering* baja al 3.º–5.º con `location = 0` y el aviso «fuera de tu ciudad preferida» |

Test: `tests/test_ranking.py::test_profile_changes_the_order_coherently`.

## Evidencia y explicación (SCRUM-49)

Cada recomendación lleva `evidence`:

```json
{
  "interest": "ciencia de datos aplicada a la aviación",
  "lines": [{"line_id": 456, "name": "Air Traffic Control (ATC)", "score": 0.1, "match": "lexical"}],
  "skills": [{"skill": "Python", "matched": false, "score": 0.07, "line": null}],
  "location": {"city": "Madrid", "preferred": false, "mobility": false},
  "source_url": "https://www.uc3m.es/…"
}
```

- `lines`: hasta 3 líneas que justifican la recomendación; `match` dice si coinciden por texto o por significado.
- `skills`: cada skill del perfil, si encaja (`matched`) y en qué línea.
- `source_url`: ficha oficial del grupo. **Toda recomendación lleva evidencia y fuente** (40 de 40 en la
  evaluación final).
- `explanation` se compone con plantillas a partir de esta evidencia; es la base de lo que luego redacta el LLM.

## Cuándo no se recomienda nada (SCRUM-55)

La búsqueda semántica siempre tiene un «vecino más cercano», y los cosenos de E5 no separan bien una consulta
ajena (el mejor grupo para «hola, ¿qué tal?» da 0,846; para las consultas del benchmark, 0,85–0,88). Por eso:

- Un grupo sin ninguna coincidencia de texto solo entra si su similitud es ≥ 0,82.
- Si **ningún** grupo coincide por texto, se exige ≥ 0,85; si no, el resultado es vacío (`status: "no_results"`).
- En el chat, además, el LLM marca `on_topic: false` y no se busca.

## Degradación

Sin modelo de embeddings (`EMBEDDINGS_ENABLED=false` o modelo no descargado) el ranking es solo léxico
(`mode: "lexical"`); `/health` lo indica en `embeddings`.
