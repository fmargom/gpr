# Registro de riesgos y de decisiones (SCRUM-18)

Documento vivo. Se revisa en cada Sprint Review y se actualiza cuando cambia un riesgo o se toma una decisión relevante.

> ⚠️ **Hay que reconciliarlo con la lista original R01–R15.** El ticket parte de los riesgos R01–R15 del plan inicial, pero esa lista no estaba en el repositorio, ni en Jira, ni en Confluence. Los riesgos de abajo se han **reconstruido** a partir de las épicas, los tickets y el análisis de fuentes del Sprint 1. El equipo debe sustituirlos o fusionarlos con los originales, manteniendo los IDs.

**Escalas:** Probabilidad / Impacto = Baja · Media · Alta. **Exposición** = P × I (Baja, Media, Alta, Crítica).
**Estados:** Abierto · En seguimiento · Mitigado · Materializado · Cerrado.

## Riesgos

| ID | Riesgo | P | I | Exp. | Mitigación | Estado |
|---|---|---|---|---|---|---|
| R-01 | Un portal cambia su estructura HTML y rompe el conector | Media | Media | Media | Scraping único (sin actualización periódica), dataset versionado (SCRUM-35), parsers con tests sobre HTML guardado | Materializado y mitigado (Sprint 1: 3 variantes de maquetación detectadas y cubiertas por tests) |
| R-02 | Un portal necesita JavaScript o tiene paginación compleja | Baja | Media | Baja | Análisis Sprint 1: UPV, UV y UC3M funcionan con HTML estático. Plan B: Playwright | Mitigado |
| R-03 | robots.txt o condiciones de uso prohíben el scraping | Media | Alta | Alta | robots.txt de UPV, UV y UC3M lo permiten para las rutas necesarias. Pendiente: revisar avisos legales de UPV y UV y las condiciones especiales de UC3M | En seguimiento |
| R-04 | Los campos mínimos no están en todas las fuentes | Alta | Media | Alta | Política de nulos; `group_type` para UPV; descripción generada a partir de las líneas | Mitigado en el modelo |
| R-05 | El nivel de grano no es homogéneo (UPV da estructuras, no grupos) | Alta | Media | Alta | D-11. Se explica en la UI y en la memoria | En seguimiento |
| R-06 | Contenido multilingüe (CA/ES/EN) que empeora la búsqueda | Alta | Media | Alta | Modelo de embeddings multilingüe (D-12), `unaccent`, campo `language` | En seguimiento |
| R-07 | Investigadores duplicados o mal fusionados entre grupos | Media | Media | Media | N:M + ids externos + `normalized_name`. Sin deduplicación entre universidades en el MVP | Mitigado en el modelo |
| R-08 | Datos personales (emails) tratados sin base legal (RGPD) | Media | Alta | Alta | No se almacenan emails ni teléfonos (D-13). Solo datos profesionales publicados | Mitigado |
| R-09 | El LLM inventa grupos o líneas (alucinaciones) | Media | Alta | Alta | El LLM solo redacta sobre resultados del recomendador, con fuentes; el ranking nunca lo hace el LLM (D-06) | Abierto |
| R-10 | Coste o límites de la API del LLM | Media | Media | Media | Un solo proveedor, límites de uso, caché de respuestas en la demo | Abierto |
| R-11 | Límites del plan gratuito (Supabase, Render, Vercel): arranque en frío, almacenamiento | Media | Media | Media | Dataset pequeño (< 5.000 líneas); avisar del arranque en frío en la demo | Abierto |
| R-12 | BD compartida Dev/Prod: un cambio en Dev rompe Prod | Media | Alta | Alta | Esquema idempotente y aditivo; datos sintéticos separables (`SEED-`, `make db-unseed`); releases al final del sprint | Abierto |
| R-13 | El alcance no cabe en los sprints | Media | Alta | Alta | MoSCoW (SCRUM-17), recortes documentados (D-07, D-09) | En seguimiento |
| R-14 | Disponibilidad irregular del equipo (exámenes, otras asignaturas) | Media | Media | Media | Tickets pequeños, seed para desacoplar backend y frontend de los conectores | Abierto |
| R-15 | Calidad de la recomendación no medible o baja | Media | Alta | Alta | Benchmark con resultados esperados y Precision@5/@10 y MRR (SCRUM-75, SCRUM-76) desde el principio | Abierto |
| R-16 | Cuota, saturación o caída de la Gemini API (plan gratuito) | Media | Media | Media | Modelo de respaldo, timeout y degradación sin LLM (D-21); `/health` informa de `llm` | En seguimiento |

## Decisiones

Formato: **contexto** (qué problema surgió) → **alternativas** → **decisión** → **justificación**.

### Decisiones de stack y de alcance ya tomadas

Fecha exacta **pendiente**: se tomaron antes del 2026-11-07 y están reflejadas en las épicas de Jira. El equipo debe completarla.

| ID | Fecha | Contexto | Alternativas | Decisión | Justificación |
|---|---|---|---|---|---|
| D-01 | < 2026-11-07 | Base de datos con búsqueda léxica y vectorial | PostgreSQL + pgvector · Elasticsearch · BD vectorial dedicada | **PostgreSQL + pgvector** | Una sola BD para datos y vectores, gratis en Supabase |
| D-02 | < 2026-11-07 | Backend | FastAPI · Django · Node | **FastAPI** (Python) | Mismo lenguaje que los conectores y los embeddings |
| D-03 | < 2026-11-07 | Frontend | Next.js · SPA en React · plantillas en el servidor | **Next.js + TypeScript + Tailwind** | Despliegue trivial en Vercel, tipado |
| D-04 | < 2026-11-07 | Hosting | Vercel + Render + Supabase · VPS propio | **Vercel (front) + Render (API) + Supabase (BD)** | Planes gratuitos, sin administrar servidores |
| D-05 | < 2026-11-07 | Entornos | 3 BD separadas · BD compartida | Local, Dev (`develop`) y Prod (`main`, al final de cada sprint); **BD compartida Dev/Prod** | Límite de proyectos gratuitos. Riesgo R-12 |
| D-06 | < 2026-11-07 | Papel del LLM | El LLM rankea · el recomendador rankea | **El ranking lo hace el recomendador, nunca el LLM.** Un único proveedor LLM por API | Explicabilidad y control de alucinaciones (R-09) |
| D-07 | < 2026-11-07 | Actualización de datos | Ingesta periódica · scraping único | **Scraping inicial único**, dataset versionado. Sin actualización periódica | Recorte de alcance (R-13) |
| D-08 | < 2026-11-07 | Migraciones | Alembic · script SQL idempotente | **`create_schema.sql` idempotente** | Menos complejidad; esquema pequeño |
| D-09 | < 2026-11-07 | Alcance del MVP | Modelo completo · modelo mínimo | Fuera: Project, Publication, Capability, Opportunity, OrganizationalUnit; comparación y oportunidades en la UI. 3 universidades: UPV, UV, UC3M | Recorte de alcance (SCRUM-17, SCRUM-19) |

### Decisiones del Sprint 1

| ID | Fecha | Contexto | Alternativas | Decisión | Justificación |
|---|---|---|---|---|---|
| D-10 | 2026-11-07 | Trazabilidad (SCRUM-26) | Entidad `SourceRecord` · `source_url` + `retrieved_at` en cada tabla | **Campos `source_url` + `retrieved_at`** en cada tabla | Más simple de consultar. El dataset crudo versionado ya guarda la procedencia completa |
| D-11 | 2026-11-07 | UPV Explora no publica grupos, solo estructuras con líneas (SCRUM-22) | Excluir UPV · otra fuente para grupos UPV · tratar la estructura como grupo | **Estructura = `research_group` con `group_type`** (institute/department/centre) | Mantiene a UPV en el MVP con 1.167 líneas. La diferencia queda explícita en los datos |
| D-12 | 2026-11-07 | Contenido en CA/ES/EN (SCRUM-23, SCRUM-25) | Traducir todo a ES · modelo multilingüe | **Un único modelo de embeddings multilingüe, 384 dims (provisional)**; léxica con `simple` + `unaccent` | Sin coste de traducción; los modelos de 384 dims son rápidos en CPU. Se revisará con el benchmark |
| D-13 | 2026-11-07 | UV publica emails de investigadores | Guardarlos · descartarlos | **No almacenar emails ni teléfonos** | Minimización de datos (RGPD); no hacen falta para recomendar (se enlaza a la ficha oficial) |
| D-14 | 2026-11-07 | Seed antes de los conectores (SCRUM-29) | Datos reales parciales · datos sintéticos | **Datos sintéticos marcados `SEED-`** con URLs `example.org`, borrables con `make db-unseed` | No se confunden con datos reales en la BD compartida (R-12) |
| D-15 | 2026-11-07 | Ciudad de UC3M para el filtro por ciudad (SCRUM-37, SCRUM-42) | Getafe (sede del rectorado) · Madrid | **Madrid**, igual que ROR (`03ths8210`) | Coherencia con un identificador externo y con lo que buscaría un usuario |
| D-16 | 2026-11-07 | Dos fichas oficiales UC3M distintas enlazan el mismo grupo VIVO (`grp2172`): fallaba la carga por clave duplicada (SCRUM-34, SCRUM-36) | Clave = id VIVO · clave = id de la ficha de uc3m.es | **`external_id = uc3m-<id de uc3m.es>`**. `build_dataset` falla si hay claves duplicadas | El id VIVO de la fuente no es fiable; el de uc3m.es es único por construcción |
| D-17 | 2026-11-07 | La UV tiene más secciones de personas de las previstas (SCRUM-32) | Ignorarlas · mapearlas | "Direcció" → director; "Membres", "Equip de treball" → member; "Col·laboradors/es" y "Personal investigador no UV" → collaborator (la institución de origen se guarda en `position`); "Persones de contacte" se ignora (no es pertenencia) | Detectado al auditar las 451 fichas: +972 pertenencias. Lista blanca + registro de secciones ignoradas |
| D-18 | 2026-11-07 | `www.uc3m.es` sirve a veces una cadena TLS incompleta y fallaba la lectura de robots.txt | Desactivar la verificación · almacén de certificados del sistema | **`truststore`** (almacén del sistema) en `PoliteClient` | Mantiene la verificación TLS y tolera la cadena incompleta |
| D-19 | 2026-11-08 | Proveedor y modelo del LLM del asistente (SCRUM-51, SCRUM-59) | Anthropic · Gemini API | **Gemini API (Google AI Studio)**, `gemini-3.5-flash` con `gemini-3.5-flash-lite` de respaldo, `thinkingLevel: minimal`, timeout 20 s y 2 intentos por modelo. Configurable con `GEMINI_MODEL` | Un único proveedor, con clave del equipo. ~1–2 s por llamada. `gemini-2.5-flash` ya no está disponible para cuentas nuevas y `gemini-3.8-flash` daba 503 por saturación |
| D-20 | 2026-11-08 | Cómo usa el chat el LLM sin que ordene resultados (SCRUM-11, SCRUM-12, SCRUM-59) | LLM elige grupos · LLM reescribe la consulta y el recomendador ordena | **El LLM solo interpreta** (conceptos con sinónimos y traducciones es/ca/en) **y redacta** con los resultados recibidos. El orden lo da `search_concepts` (SQL, determinista): conceptos cubiertos > misma línea con todos > intensidad | Trazable y sin alucinaciones de grupos. Corrige el hueco multilingüe: benchmark P@5 0,375 → 0,475–0,525 y MRR 0,766 → 0,938 (`docs/evaluacion/resultados-asistente-2026-11-08.md`) |
| D-21 | 2026-11-08 | Qué hace `/chat` si el LLM falla | Error 503 · degradar | **Degradar**: búsqueda con el texto del usuario y respuesta de plantilla (`mode: "lexical"`). Solo la BD caída devuelve 503 | El asistente sigue siendo útil si Gemini está saturado o sin cuota (R-16) |

### Problemas de calidad detectados en el dataset 2026-11-07 (SCRUM-40)

Informe completo: [docs/calidad/informe-calidad-2026-11-07.md](../calidad/informe-calidad-2026-11-07.md).

| Problema | Alcance | Tratamiento |
|---|---|---|
| Variantes de maquetación no previstas: líneas en `<p>` (UV, 81 grupos), texto numerado (UC3M, 4 grupos) | Antes de corregir: 18 % de grupos UV y 6 % de UC3M sin líneas | Parsers ampliados, con tests sobre los fixtures reales. Quedan 6 grupos sin líneas porque la fuente no las publica |
| Error propio de parseo: el nombre de 249 grupos UV quedó sustituido por el de un investigador externo | Detectado al revisar resultados de búsqueda; corregido antes de cerrar el sprint | Corregido, con test de regresión y una métrica nueva en el informe ("grupos cuyo nombre es el de un investigador") |
| UPV sin investigadores nominales | 67 estructuras | Aceptado (política de nulos). Riesgo R-04 |
| UC3M sin descripción de grupo ni de línea | 136 grupos | Aceptado: la búsqueda usa nombre + líneas. La semántica (Sprint 2) lo compensará en parte |
| Idioma no detectable en 4 grupos UC3M (textos muy cortos) | 4 grupos | `language = NULL` |
| `www.uv.es` devuelve HTTP 429 a 1 petición/s | 38 respuestas 429 en el scraping completo, todas recuperadas con reintento | Intervalo de 3 s para uv.es y respeto de `Retry-After` (R-01, R-02) |
