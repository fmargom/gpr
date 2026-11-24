# API del backend: /search, /recommend, /chat, /report y contratos SCRUM-99

Documentación interactiva: `GET /docs` (OpenAPI) en cada entorno. Errores comunes: **422** si la entrada no
es válida y **503** si la base de datos no está disponible (`{"detail": "Base de datos no disponible"}`).

| Endpoint | Para qué | LLM | Ticket |
|---|---|---|---|
| `GET /health` | Estado: `{"status", "env", "db", "llm", "embeddings"}` | — | SCRUM-57 |
| `GET /search` | Búsqueda léxica, semántica o híbrida con filtros (explorador) | No | SCRUM-79, 45, 127 |
| `GET /groups`, `GET /groups/{id}` | Listado de grupos con filtros y ficha completa | No | SCRUM-127 |
| `GET /research-lines` | Búsqueda y listado de líneas con filtros | No | SCRUM-127 |
| `POST /recommend` | Recomendación con score desglosado, perfil y evidencia | No | SCRUM-59, 47–49 |
| `POST /chat` | Asistente conversacional | Gemini (si hay clave) | SCRUM-59, 52, 53, 55, 82, 122 |
| `POST /report` | Informe narrativo con datos para las gráficas | Gemini (si hay clave) | SCRUM-84 |

`/health`: `db` = `ok | error | not_configured`; `llm` = `configured | not_configured`;
`embeddings` = `ready | loading | disabled | error`.

## GET /search

`q` (2–200 caracteres), filtros `university`, `city`, `group_type`, `area` (área del grupo, exacta sin acentos ni
mayúsculas), `sdg` (1–17, alguna línea con ese ODS), `active` (`true`/`false`; sin él no se filtra), todos repetibles
salvo `active`; `limit` (1–50), `offset` y **`mode`**:

| `mode` | Qué hace |
|---|---|
| `lexical` (por defecto) | Palabras de la consulta en nombre, descripción, área y líneas (`search_lexical`) |
| `semantic` | Similitud coseno entre el embedding de la consulta y los de líneas y grupos (`search_semantic_groups`); devuelve los grupos con similitud ≥ 0,80 y el `score` reescalado a 0–1 |
| `hybrid` | El recomendador sin perfil: 60 % semántica + 40 % léxica. Es el modo por defecto del explorador |

La respuesta incluye el `mode` realmente usado: sin modelo de embeddings, `semantic` e `hybrid` degradan a
`lexical`. `matched_fields` puede incluir `semantic` (coincide por significado) y cada línea de `matched_lines`
lleva `match: "lexical" | "semantic"`. Tiempo de respuesta en local con el modelo cargado: 10–20 ms.

Cada resultado trae además (SCRUM-127) `area`, `active`, `dominant_sdg`, `sdgs` y los recuentos `n_lines`,
`n_researchers`, `n_publications` y `n_projects`, para que el explorador dibuje los especímenes sin otra consulta.
Con `area`, `sdg` o `active` el filtro se aplica sobre los 100 primeros candidatos de la búsqueda base
(`FILTER_WINDOW`) y `total` cuenta los que lo pasan dentro de esa ventana.

## GET /groups (SCRUM-127)

Grupos **no duplicados** (`duplicate_of IS NULL`), por defecto solo **activos**. Parámetros opcionales:

| Parámetro | Efecto |
|---|---|
| `q` | subcadena en nombre o acrónimo (sin acentos ni mayúsculas) |
| `university`, `city`, `group_type`, `area`, `sdg` (repetibles) | mismos filtros que `/search` (aquí `university` admite cualquier código) |
| `active` | `true` (por defecto), `false` (solo en reposo) o `all` |
| `order` | `name` (por defecto) o `activity` (publicaciones + 3 × proyectos, de más a menos) |
| `limit` (1–100, 20), `offset` | paginación; `total` es el recuento sin paginar |

Cada elemento: `id`, `name`, `acronym`, `group_type`, `area`, `active`, `university_code`, `university_name`,
`city`, `official_url`, `retrieved_at`, `n_lines`, `n_researchers` (sin duplicados), `n_publications`,
`n_projects`, `dominant_sdg` (ODS más frecuente entre sus líneas; empate → el menor) y `sdgs`.

## GET /groups/{id} (SCRUM-127)

Ficha completa (404 si no existe; devuelve también grupos en reposo o duplicados, con `active` y `duplicate_of`):
datos del grupo y recuentos como en `/groups`, `university` (`code`, `name`, `short_name`, `city`, `website`),
`lines` (con `sdg` de cada una), `researchers` (`role`, `position`, `orcid`, `profile_url`; dirección primero),
`publications` (las 10 más recientes), `projects` (hasta 20, con `source` y `role`), `projects_note` (aviso de
precisión si alguno viene de CORDIS: los vínculos aciertan ~73 %), `sdg_breakdown` (ODS con nº de líneas),
`retrieved_at` y `sources` (portal oficial, fuente de extracción, `source_record` y OpenAlex/CORDIS si aportan
datos). La ficha del frontend (`/grupos/[id]`) la usa y, si la API falla, vuelve a la lectura directa de Supabase.

## GET /research-lines (SCRUM-127)

Líneas de grupos no duplicados (por defecto activos). `q` (palabras en nombre, categoría y descripción, mismo
analizador que `/search`; ordena por relevancia), `university`, `city`, `group_type`, `area` (del grupo), `sdg`
(de la línea), `group_id`, `active` (`true`/`false`/`all`), `limit` (1–100), `offset`. Cada elemento: `id`, `name`,
`description`, `category`, `language`, `sdg` y `group` (`id`, `name`, `acronym`, `group_type`, `university_code`,
`city`).

## SCRUM-129: unidades, palabras clave, financiador y feedback

- `GET /groups?unit_id=` filtra por unidad organizativa. `GET /groups/{id}` añade `unit` (`{id, name, type,
  parent_unit_id}` o `null`), `keywords` en cada línea y `funder` en cada proyecto.
- `GET /research-lines` añade `keywords` (lista, máx. 8) a cada línea.
- `GET /opportunities?type=` admite también `tfg`, `tfm` y `hosting_offer`.

## SCRUM-136: keywords en la búsqueda y unidad organizativa

- **Búsqueda léxica con keywords.** `search_lexical`, `search_concepts` y `GET /research-lines?q=` casan también
  con `research_line.keywords` (columna `keywords_tsv`, peso B; ver modelo de datos). Nueva evidencia:
  `matched_fields` puede incluir `line.keywords` («coincide por palabra clave») y cada línea de `matched_lines`
  (en `/search` y `/recommend`, y `evidence.lines` en `/recommend`) lleva `keywords`: las palabras clave de esa
  línea que casan con la consulta (`[]` si ninguna). La `explanation` de `/recommend` añade «Coincide por palabra
  clave: …» cuando las hay.
- **`GET /search?unit_id=`** (repetible, ≥ 1): filtra por unidad organizativa, igual que `area`/`sdg`/`active`
  (sobre la ventana de candidatos). Cada resultado trae `unit_id`, `unit_name` y `parent_unit_name` (o `null`).
- **`GET /groups/{id}`**: `unit` añade `parent` (`{id, name, type}` de la unidad padre, o `null`).
- **`GET /universities/{code}/units`**: lista de `{id, name, type, parent_unit_id, groups}` (grupos activos y no
  duplicados asignados directamente a la unidad), ordenada por nombre; `[]` si aún no hay unidades; 404 si la
  universidad no existe. La ficha de universidad la usa para la sección «Unidades» (con respaldo en Supabase).

### POST /feedback

Valoración humana 👍/👎 de una recomendación (chat e informe). Cuerpo:

```json
{"query": "aprendizaje automático en salud", "group_id": 42, "rating": 1,
 "comment": null, "weights_version": "w-2026.11-v6", "session_hash": "a1b2c3"}
```

- `rating` ∈ {-1, 1}; `query` 1–500 caracteres; `comment` ≤ 500; `session_hash` alfanumérico ≤ 64;
  `weights_version` por defecto la versión actual de pesos.
- 201 `{"ok": true}`; 404 si el grupo no existe; 422 si no valida; 429 si una IP supera 30 votos/minuto
  (límite en memoria; la IP no se guarda).
- No hay endpoint de lectura: el resumen se obtiene con `evaluation/feedback_report.py` (ver `ranking.md`).

## POST /recommend

```json
{"q": "ciencia de datos aplicada a la aviación", "university": null, "city": null, "group_type": null,
 "limit": 5, "skills": ["Python"], "preferred_city": ["Valencia"], "mobility": false}
```

`q` de 2 a 500 caracteres; `limit` de 1 a 20. `skills`, `preferred_city` y `mobility` son el perfil: ajustan el
orden, no filtran. Respuesta: `{query, total, mode: "hybrid" | "lexical", weights_version, weights, recommendations}`.
Variables, pesos y evidencia: [recomendador.md](recomendador.md).

## POST /chat

```json
{"messages": [{"role": "user", "content": "Busco grupos de ciencia de datos aplicada a la aviación"}]}
```

1 a 20 mensajes de 1 a 2000 caracteres, `role` `user` o `assistant`; el último debe ser del usuario.

| Campo de la respuesta | Contenido |
|---|---|
| `reply` | Texto del asistente. Cita cada grupo como `**Nombre** [n]` |
| `recommendations[]` | Hasta 5 recomendaciones (mismo formato que `/recommend`) |
| `sources[]` | `{n, group_id, group_name, university_code, url}`: fuente oficial de cada cita `[n]` (SCRUM-53) |
| `mode` | `llm`: Gemini interpretó y redactó. `lexical`: sin LLM (texto literal y plantilla) |
| `status` | `ok`, `no_results` o `off_topic` (SCRUM-55) |
| `suggestions[]` | Temas para reformular cuando no hay resultados o la consulta no es del dominio |
| `search_query` | Lo que se pasó al recomendador (trazabilidad) |
| `profile` | Perfil estructurado extraído de la conversación (SCRUM-52); `null` sin LLM |
| `missing_fields[]` | Datos del perfil que faltan: `interest`, `education`, `skills`, `location`, `goal` |
| `report_ready`, `report_request` | Si hay información suficiente para el informe, el cuerpo listo para `POST /report` (SCRUM-82) |

### Flujo

1. **Interpretar** (Gemini, JSON validado con Pydantic): conceptos de búsqueda con sinónimos y traducciones,
   filtro de universidad si el usuario lo pide, `on_topic`, idioma y **perfil**: `interest_area`, `education`,
   `skills`, `location`, `preferred_cities`, `mobility`, `goal`. Lo que el usuario no ha dicho es `null` o `[]`;
   además, `ground_profile` descarta cualquier valor que no comparta palabras con sus mensajes.
2. **Recomendar** (sin LLM): `ranking.rank` con conceptos, semántica y perfil.
3. **Redactar** (Gemini, texto): recibe los resultados, el estado y las sugerencias. Solo puede citar esos grupos,
   con `[n]`, y no escribe URLs. `validate_reply` descarta la respuesta si contiene una URL, una cita que no existe
   o un nombre en negrita que no es un grupo recuperado; entonces se responde con la plantilla.

### Información suficiente para el informe (SCRUM-82)

`report_ready` es `true` cuando hay resultados, se conoce el interés y se cumple una de estas condiciones:

- se conocen al menos **2 de estos 4 datos**: formación, skills, ubicación o movilidad, objetivo;
- el usuario pide expresamente el informe.

Mientras no se cumple, el asistente termina su respuesta con **una** pregunta sobre el primer dato que falta.

### Sin resultados y fuera de dominio (SCRUM-55)

- `off_topic`: el LLM detecta que no se piden grupos (saludos, recetas…). No se busca.
- `no_results`: ningún grupo tiene evidencia suficiente (ver [recomendador.md](recomendador.md)). No se muestra
  ninguna tarjeta y la respuesta lo dice con franqueza.
- En los dos casos `suggestions` trae 2–4 temas, que la interfaz muestra como botones.

### Comparar y oportunidades (SCRUM-122)

Campos opcionales nuevos (el frontend actual los puede ignorar):

| Campo | Contenido |
|---|---|
| `intent` | `recommend` (por defecto), `compare` u `opportunities` |
| `comparison` | Si `intent=compare`: lo mismo que `GET /compare` (`kind`, `items`) más `topic`, `topic_affinity` (`{id: alta\|media\|baja}`) y `conclusion` |
| `opportunities[]` | Oportunidades abiertas o próximas (formato de `/opportunities`), nunca caducadas, máx. 5 |
| `opportunities_note` | Cómo se han relacionado (grupos, perfil, tipo) y aviso de que la afinidad es orientativa |

**Comparar.** Se detecta sin LLM ("compara…", "vs", "frente a", "¿cuál es mejor…?", "diferencias entre…"). Los
elementos se resuelven así, en este orden:

1. Grupos citados en la respuesta anterior (`**Nombre** [n]`) a los que se refiere el mensaje por nombre, `[n]`,
   número u ordinal ("el primero y el tercero"), o todos con "estos/ambos"; también siglas de grupo escritas en el
   mensaje ("compara PRHLT y VRAIN"). Con 2–4 grupos → comparación de grupos.
2. Dos o más universidades del catálogo con un tema ("UPV vs UC3M en robótica") → el recomendador elige el grupo
   más afín al tema en cada universidad y se comparan esos grupos (`topic_affinity`, y `sources` para las citas).
   Sin tema, o si no hay grupos del tema en al menos dos → comparación global de universidades.
3. Si no se resuelven dos elementos, se pide aclaración (`status: no_results`) sin inventar.

Los datos salen de la lógica de `/compare` (`compare._group_items` / `_university_items`). La tabla y la
conclusión se generan con plantilla: quién tiene más líneas, investigadores, publicaciones y proyectos, la afinidad
con el tema y la advertencia de que son recuentos de los portales (volumen, no calidad). Con Gemini, el LLM puede
redactar la conclusión, pero se descarta si contiene cifras, nombres, URLs o tablas que no estén en los datos.

**Oportunidades.** Tras recomendar grupos, o si el mensaje pregunta por becas, ayudas, contratos, TFG/TFM,
prácticas, doctorado o postdoc, se consulta `/opportunities` (misma función, filtros por defecto: solo `open` y
`upcoming` con plazo no vencido): primero por `group_id` de los grupos recomendados y, si el usuario las pide, por
afinidad semántica con su perfil (`min_score` 0,75; sin embeddings se omite) y, en último caso, por tipo y plazo.
La respuesta añade una lista con título enlazado, organización y plazo, y la nota de incertidumbre. Si falla la
consulta, el chat responde igual sin oportunidades.

El ranking nunca lo hace el LLM (D-20). Si Gemini falla, el chat degrada en vez de dar error (D-21).

## POST /report

Contrato completo en [informe-contrato.md](informe-contrato.md).

## Universidades, comparador y oportunidades (SCRUM-99 / SCRUM-111)

Contrato fijado en SCRUM-99. `/universities`, `/universities/{code}/stats` y `/compare` consultan ya la BD
(SCRUM-111) mediante las vistas `gpr_group_stats`, `gpr_university_stats` y la función `gpr_sdg_counts` de
`db/stats.sql`; solo cuentan grupos **activos y no duplicados**. Sin BD responden 503. `top_areas`: grupos por
`area` (universidad) o líneas por `category` (grupo); `sdg`: ODS de las líneas; `cities`: la ciudad de la
universidad (los grupos no tienen campus propio). `/opportunities` con datos reales desde SCRUM-108.
Modelos Pydantic en `backend/app/universities.py`, `compare.py` y `opportunities.py`; tipos TypeScript
equivalentes en `frontend/src/types/domain.ts`.

### GET /universities

Lista de `University`: `code`, `name`, `short_name`, `city`, `region`, `website`, `ror_id`, `latitude`,
`longitude`, `image_url`, `image_credit`, `logo_url`, `groups` (grupos activos).

### GET /universities/{code}/stats

`code` sin distinguir mayúsculas; 404 si no existe.

```json
{"code": "UPV", "name": "Universitat Politècnica de València",
 "kpis": {"groups": 67, "lines": 1121, "researchers": 1890, "publications": 4210, "projects": 312},
 "top_areas": [{"label": "Ingeniería", "count": 24}],
 "sdg": [{"sdg": 9, "count": 310}],
 "cities": [{"label": "Valencia", "count": 58}],
 "group_types": [{"label": "institute", "count": 41}]}
```

### GET /compare?ids=

2–4 ids distintos separados por comas, todos del mismo tipo: códigos de universidad (`ids=UPV,UV`) o ids
numéricos de grupo (`ids=101,202`). Respuesta `{"kind": "university" | "group", "items": [CompareItem]}`;
cada `CompareItem` trae `id`, `name`, `university_code`, `city`, `kpis` (en grupos, sin `groups`), `top_areas`
y `sdg`. 422 si hay menos de 2 o más de 4, o si se mezclan tipos; 404 si alguno no existe.

### GET /opportunities

Datos reales (SCRUM-108) de la tabla `opportunity`. Todos los parámetros son opcionales:

| Parámetro | Efecto |
|---|---|
| `type` (repetible) | `phd`, `postdoc`, `contract`, `grant`, `internship`, `scholarship`, `other` |
| `level` | igualdad sin mayúsculas ni acentos (`grado`, `master`, `doctorado`, `postdoc`…) |
| `status` (repetible) | por defecto `open` y `upcoming` |
| `include_expired` | `false` por defecto: nunca devuelve plazos vencidos (`deadline < hoy`) salvo que se pida |
| `university` | código (`UPV`): ligada a un grupo de esa universidad o con su nombre en `organization` |
| `location`, `q` | subcadena sin mayúsculas ni acentos (`q` en título, organización y descripción) |
| `group_id` | solo las ligadas al grupo en `opportunity_group`; `score` = afinidad con el grupo |
| `profile` | texto libre del estudiante (intereses, CV): se codifica como consulta E5 y `score` = coseno |
| `min_score` | umbral 0–1 para `group_id`/`profile` (por defecto 0) |
| `limit` (1–100, 20), `offset` | paginación; `total` es el recuento sin paginar |

Orden: por `score` descendente si hay `group_id` o `profile`; si no, por `deadline` ascendente (sin plazo al
final). `profile` sin modelo de embeddings cargado → 503. Sin base de datos → 503.

```json
{"total": 3, "limit": 20, "offset": 0,
 "items": [{"id": 12, "type": "phd", "title": "Contrato predoctoral en hidrología y cambio climático",
            "organization": "Agencia Estatal de Investigación", "description": "…", "eligibility": null,
            "level": "doctorado", "location": "Valencia", "deadline": "2026-12-21", "status": "open",
            "url": "https://…", "source": "aei", "group_ids": [2, 7], "score": 0.87}]}
```

`GET /groups/{group_id}/opportunities` es un atajo de `/opportunities?group_id=` (abiertas/próximas, por afinidad).

**Elegibilidad e incertidumbre (OPP-13/OPP-14, SCRUM-127).** Cada oportunidad (aquí y en `/chat`) trae:

- `eligibility_summary`: quién puede optar. Por `level` (grado, máster, doctorado, postdoc) o, si falta, por `type`,
  más la primera frase de `eligibility` recortada a 160 caracteres («Requisitos según la fuente: …»).
- `uncertainty` (`alta` | `media` | `baja`): suma de señales de duda — afinidad desconocida o entre 0,4 y 0,6 (+1),
  menor de 0,4 (+2); sin plazo publicado (+1); fuente que no es oficial (`euraxess`, `bdns`, `aei`) (+1). 0 → baja,
  1–2 → media, 3 o más → alta.

Las fichas de oportunidades del chat y de la ficha de grupo muestran ambos campos.

**Afinidad** (`make data-opportunities`, último paso `pipeline.opportunities.affinity`): calcula
`opportunity.embedding` (multilingual-e5-small fp32, prefijo `passage:`, texto = título + organización + nivel +
descripción) solo para las que no lo tienen (`--force` para todas) y reescribe `opportunity_group` en una
transacción con los `--top 5` grupos activos más cercanos con coseno ≥ `--min-score 0.80`. Idempotente.

### GET /network (SCRUM-121)

Grafo «micelio» para el atlas `/mapa`: dos grupos activos (no duplicados) quedan unidos si comparten
proyectos (`group_project`) o publicaciones (`group_publication`). Modelo en `backend/app/network.py`.

| Parámetro | Efecto |
|---|---|
| `limit` (1–1000, 300) | máximo de aristas, las de más `weight` primero; `truncated: true` si había más |
| `university` | código (`UPV`): solo aristas con un extremo en esa universidad y, además, **todos** sus grupos activos como nodos (zoom del atlas) |

```json
{"nodes": [{"id": 12, "name": "Grupo de Visión", "acronym": "GV", "university_code": "UPV", "area": "Ingeniería",
            "lines": 4, "researchers": 18, "publications": 120, "projects": 6}],
 "edges": [{"source": 12, "target": 40, "shared_projects": 2, "shared_publications": 5, "weight": 7}],
 "truncated": false}
```

Aristas sin repetir (`source < target`). Sin datos de proyectos/publicaciones → `edges: []` (el frontend oculta
la capa). Sin base de datos → 503.

## Configuración

| Variable | Por defecto | |
|---|---|---|
| `GEMINI_API_KEY` | — | Google AI Studio. Sin ella, `/chat` y `/report` funcionan con plantillas |
| `GEMINI_MODEL` | `gemini-3.5-flash` | |
| `GEMINI_FALLBACK_MODEL` | `gemini-3.5-flash-lite` | Se usa si el principal da 429/5xx o timeout |
| `LLM_TIMEOUT_S` | `20` | Por llamada |
| `EMBEDDINGS_ENABLED` | `true` | `false`: búsqueda y recomendador solo léxicos |
| `EMBEDDING_THREADS` | `1` | Hilos de ONNX Runtime |
| `GPR_MODEL_DIR` | `models/` | Carpeta del modelo de embeddings (en la imagen Docker: `/app/models`) |

La clave va en `.env` (local) y como secreto en Render (`sync: false`); nunca en el repositorio ni en el frontend.

## Evaluación

```bash
uv run python -m evaluation.run --system lexical|semantic|hybrid|concepts|recommender
uv run python -m evaluation.final --check-urls     # todos los sistemas + trazabilidad + duplicados
uv run python -m evaluation.hallucination          # test de alucinaciones (usa Gemini)
```

Resultados en [docs/evaluacion/](../evaluacion/): recomendador P@5 0,575 · P@10 0,388 · MRR 0,938 (relevancia ≥ 1).

### LLM (SCRUM-129)

| Variable | Por defecto | Uso |
|---|---|---|
| `LLM_PROVIDER` | vacío | `gemini`, `ollama` o `none`. Vacío: `gemini` si hay `GEMINI_API_KEY`; si no, `none` (plantillas). |
| `OLLAMA_URL` | `http://localhost:11434` | API de Ollama (`http://ollama:11434` desde docker-compose). |
| `OLLAMA_MODEL` | `qwen2.5:3b` | Modelo local (hay que hacer `ollama pull` antes). |

Ambos proveedores comparten `LLM_TIMEOUT_S`, 2 intentos por modelo y el mismo fallback a plantillas.
