# Informe narrativo: estructura y contrato JSON (SCRUM-81)

Épica SCRUM-80. Backend: [`backend/app/report.py`](../../backend/app/report.py) (modelos Pydantic = contrato).
Frontend: [`frontend/src/lib/report.ts`](../../frontend/src/lib/report.ts) (mismos tipos en TypeScript) y
`/informe`. Esquema completo y ejemplos: `GET /docs` → `POST /report`.

## Flujo

1. El chat decide que hay información suficiente (SCRUM-82): `report_ready: true` y `report_request` relleno.
2. El usuario pulsa «Ver sugerencia completa» (SCRUM-85): el frontend guarda `report_request` en `sessionStorage`
   y navega a `/informe`.
3. `/informe` envía `report_request` a `POST /report` y pinta la respuesta (SCRUM-86 a 89).

## Petición: `POST /report`

```json
{
  "query": "ciencia de datos aplicada a la aviación",
  "concepts": [["ciencia de datos", "data science"], ["aviación", "aviation"]],
  "universities": null,
  "profile": {
    "interest_area": "ciencia de datos aplicada a la aviación", "education": "ingeniera informática",
    "skills": ["Python"], "location": "Valencia", "preferred_cities": ["Valencia"], "mobility": true,
    "goal": "doctorado"
  },
  "language": "es"
}
```

`query` 2–400 caracteres; `concepts` hasta 3 conceptos de 1–12 términos (si faltan, se busca con `query`);
`language` `es | ca | en`. Errores: 422 (entrada no válida) y 503 (base de datos no disponible).

## Respuesta

| Campo | Contenido |
|---|---|
| `status` | `ok` o `no_results` (sin alternativas: una sola sección que lo explica, gráficas vacías y `suggestions`) |
| `title`, `summary` | Título y resumen de una o dos frases |
| `profile` | El perfil recibido |
| `sections[]` | Secciones narrativas, en orden fijo (tabla siguiente) |
| `alternatives[]` | Hasta 5 alternativas en el orden del recomendador |
| `charts` | Datos de las cuatro gráficas |
| `sources[]` | `{n, group_id, group_name, university_code, url}`: ficha oficial de cada alternativa |
| `traceability` | `search_query`, `candidates`, `ranking_mode`, `weights_version`, `weights`, `narrative` (`llm`, `template` o `mixed`) |

### Secciones

Cada sección: `{id, title, body, chart, sources, written_by}`. `body` cita los grupos como `**Nombre** [n]`; la
interfaz convierte `[n]` en el enlace a `sources[n].url`. `sources` son las fuentes citadas en esa sección.

| `id` | Título | Gráfica (`chart`) |
|---|---|---|
| `profile` | Lo que sabemos de ti | — |
| `recommendation` | Nuestra recomendación | `affinity` |
| `alternatives` | Alternativas y qué ganas con cada una | `tradeoff` |
| `location` | Dónde están | `map` |
| `impact` | Impacto social (ODS) | `sdg` |
| `next_steps` | Siguientes pasos | — |

### Alternativas

Una `Recommendation` (ver [recomendador.md](recomendador.md)) más: `n` (posición y número de cita), `n_lines`,
`n_researchers` (`null` si la fuente no los publica), `sdgs[] {sdg, name, lines}`, `criteria` y `criteria_display`,
`pros[]`, `cons[]`, `tradeoff` (qué se gana y qué se cede) y `retrieved_at`.

### Gráficas

| Clave | Para | Datos |
|---|---|---|
| `affinity` (SCRUM-87, SCRUM-90) | Barras apiladas por grupo y, como vista alternativa, un gráfico de araña por alternativa con las variables del ranking (solo si aplican tres o más) | `components[] {key, label, weight}` (solo las variables que aplican; los pesos suman 1) y `groups[] {n, group_id, label, university_code, score, affinity, contributions, components}`. Las aportaciones suman el `score` |
| `tradeoff` (SCRUM-88) | Gráfico de araña y tabla | `criteria[] {key, label, description}` (ejes) y `series[] {n, group_id, label, values, display}`. `values` de 0 a 1; `null` = sin datos |
| `map` (SCRUM-89) | Mapa | `universities[] {code, name, city, latitude, longitude, preferred, groups[]}`; incluye las tres universidades |
| `sdg` (SCRUM-92) | ODS | `goals[] {sdg, name, groups[] {n, group_id, lines}}` |

Criterios del trade-off (más es mejor):

| `key` | Criterio | Cálculo |
|---|---|---|
| `topic` | Afinidad temática | Variables `semantic` y `lexical` ponderadas |
| `skills` | Encaje de skills | Variable `skills` (el eje desaparece si el perfil no tiene skills) |
| `location` | Ubicación | Variable `location` (desaparece si no hay ciudad preferida) |
| `breadth` | Amplitud | Número de líneas, escala logarítmica (40 = 1) |
| `team` | Equipo | Número de investigadores, escala logarítmica (60 = 1); `null` en la UPV, que no los publica |
| `impact` | Impacto social | Proporción de líneas con algún ODS (50 % = 1) |

«Proyectos activos» y «oportunidades», que mencionaba el ticket, no existen en el modelo de datos del MVP (D-09)
y no se incluyen.

## Garantías (SCRUM-83, SCRUM-91)

- Alternativas, orden y cifras salen del recomendador y de la base de datos. El LLM recibe ese contexto
  estructurado y solo redacta.
- Cada texto del LLM se valida (`validate_text`): citas `[n]` existentes, ninguna URL, nombres en negrita que sean
  alternativas y cifras presentes en el contexto. La sección que falla se sustituye por su plantilla
  (`written_by: "template"`). Sin LLM, todo el informe sale de plantillas.
- Las gráficas se calculan de los mismos objetos que las tarjetas, así que coinciden con el ranking.
- Tests: `tests/test_report.py`.
