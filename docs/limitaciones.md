# Limitaciones conocidas de InvestigaES v1.0 (SCRUM-124)

Qué **no** hace bien InvestigaES, por qué y qué se ha hecho al respecto. Complementa la
[arquitectura](arquitectura.md) y el [registro de riesgos y decisiones](gestion/registro-riesgos-decisiones.md).

## 1. Alcance de universidades

InvestigaES cubre **10 universidades** (`data/universities.csv`):

| Vía | Universidades | Ficha |
|---|---|---|
| Portal propio | UPV, UV, UC3M, UA, UPM, UGR | [fuentes/](fuentes/README.md) |
| Dialnet CRIS | La Rioja (UNIRIOJA), Alcalá (UAH), León (ULE), Burgos (UBU) | [dialnet-cris.md](fuentes/dialnet-cris.md) |

No es un catálogo nacional: una persona interesada en otra universidad no encontrará sus grupos. Se eligieron
universidades con datos accesibles respetando sus condiciones; la cobertura depende de lo que cada portal publica.

### Fuentes bloqueadas (no se eluden)

La política del proyecto es **no saltarse** medidas anti-bot ni `robots.txt` (R-03). Por eso quedan fuera:

| Fuente | Motivo | Ficha |
|---|---|---|
| **UCLM** | Todos sus hosts responden 403 con un **reto JavaScript de Azure WAF** (Application Gateway), incluido `robots.txt`. Superarlo exigiría un navegador headless o suplantar el User-Agent | [uclm.md](fuentes/uclm.md) |
| **UPCT** | Su `robots.txt` **excluye por nombre a los agentes de IA** (ClaudeBot, anthropic-ai, Claude-Web…) y a rastreadores genéricos, y prohíbe las páginas de búsqueda. Alternativa: pedir permiso o un volcado a la OTRI | [upct.md](fuentes/upct.md) |
| **EURAXESS** | `robots.txt` prohíbe URLs con parámetros (filtro por país) y la paginación permitida devuelve **403 del WAF**. Las oportunidades salen de **AEI y BDNS** | [euraxess.md](fuentes/euraxess.md), [aei-bdns.md](fuentes/aei-bdns.md) |
| UGR (Dialnet CRIS) | `produccioncientifica.ugr.es` responde 503 con reto JS. Se usa el portal de la OTRI (`ofertaimasd.ugr.es`) | [ugr.md](fuentes/ugr.md) |
| UPM (Portal Científico) | El listado se carga por JS desde endpoints que fallan sin sesión. Se usa la API REST pública del HUB | [upm.md](fuentes/upm.md) |
| Extremadura, Salamanca, ULPGC | SSO, plataforma distinta o sin respuesta | [dialnet-cris.md](fuentes/dialnet-cris.md) |

### Dialnet CRIS: habilitado con condiciones

El `robots.txt` de los portales Dialnet CRIS **excluye por nombre a rastreadores de IA** (`GPTBot`, `ClaudeBot`) y
SEO. El conector **no es un rastreador de IA**: usa el User-Agent propio del proyecto
(`GPR-research-bot/0.1`), solo pide **rutas permitidas para `User-agent: *`** y espera **≥ 5 s entre peticiones por
host**. Su uso está **habilitado por decisión del equipo**. Dialnet aplica límites de acceso: si responde **503
("ha sobrepasado los límites de acceso")** de forma sostenida, hay que **parar** ese conector (`ETL_DISABLED_CONNECTORS`;
nunca cambiar de User-Agent ni usar proxies) y **pedir permiso a Dialnet** antes de volver a lanzarlo.
`PoliteClient` solo reintenta con *backoff* los 503 aislados.

## 2. Calidad y homogeneidad de los datos

- **Grano desigual:** la UPV publica estructuras (institutos, departamentos, centros) en lugar de grupos (D-11);
  el ranking las penaliza ligeramente (`structure_factor`), pero no son comparables 1:1 con un grupo.
- **Descripciones vacías:** UC3M no publica descripción de grupo ni de línea; en **Dialnet CRIS la descripción
  del grupo está casi siempre vacía**. La búsqueda se apoya en el nombre y las líneas.
- **Investigadores:** la UPV solo da recuentos (sin nombres); UGR no publica personas. El criterio «equipo» del
  informe y la red de colaboración no existen para esas universidades.
- **Investigadores homónimos** entre universidades: solo se informa; la fusión automática se limita a la misma
  universidad (R-07).
- **Idioma:** contenido mezclado en CA/ES/EN; los textos muy cortos quedan sin idioma detectado.
- Las cifras actuales de cobertura y duplicados se miden con `make eval-all` ([evaluacion-v1.md](evaluacion/evaluacion-v1.md)).

## 3. Enriquecimiento (publicaciones y proyectos)

- **OpenAlex:** el casamiento investigador ↔ autor es conservador (ORCID si existe; si no, nombre + ROR con un único
  candidato compatible). En la prueba con UC3M se casó el **55 %** de los investigadores, con precisión 11/11 en la
  muestra: se prefiere perder cobertura a atribuir publicaciones ajenas. Los datasets no traen ORCID, y las
  universidades sin investigadores nominales (UPV, UGR) no tienen publicaciones
  ([openalex-2026-11-21.md](calidad/openalex-2026-11-21.md)).
- **CORDIS:** los datos indican la participación de la **universidad**, no del grupo. El vínculo con grupos es
  inferido por similitud semántica; precisión estimada **~73 %** (22 de 30 vínculos revisados). Por eso la interfaz
  los muestra como **«proyectos relacionados»**, nunca como participación confirmada ([cordis.md](fuentes/cordis.md)).
- **Recuentos = volumen, no calidad:** número de publicaciones, proyectos o investigadores miden la actividad
  registrada en las fuentes, no la calidad de un grupo. La comparación y el asistente lo dicen explícitamente y no
  emiten juicios de calidad.

## 4. Recomendación y evaluación

- **Umbrales no calibrados con datos de Prod:** las bandas de afinidad (alta ≥ 0,60, media ≥ 0,40), los rangos de
  reescalado semántico (0,78–0,88) y el umbral de afinidad de oportunidades se fijaron con el benchmark y el dataset
  inicial (3 universidades). No se han recalibrado con el catálogo completo ni con uso real; el peso de
  «completitud» está a 0 hasta poder calibrarlo ([ranking.md](desarrollo/ranking.md)).
- **Benchmark pequeño:** 8 consultas con juicios de una sola persona asistida por IA; los pesos se ajustaron con
  ese mismo benchmark, así que las cifras son optimistas.
- **ODS orientativos:** clasificación zero-shot; muchas líneas quedan sin ODS ([ods.md](evaluacion/ods.md)).
- **El LLM varía entre ejecuciones:** los conceptos interpretados pueden cambiar algo y, con ellos, las afinidades.
  El orden lo decide siempre el recomendador (D-06).
- **El mapa sitúa universidades, no grupos** (D-31).

## 5. Infraestructura (planes gratuitos)

- **Render free:** el backend **duerme tras ~15 min** sin tráfico (primer acceso 30–60 s) y tiene **512 MB** de
  RAM; por eso el modelo de embeddings es pequeño y cuantizado (D-22). Ver el calentamiento en
  [release.md](desarrollo/release.md).
- **Gemini:** cuota del plan gratuito; si se agota o falla, el asistente y el informe responden con plantillas (D-21).
- **Supabase:** una sola BD compartida por Dev y Prod (D-05, R-12): solo cambios aditivos.
- **ETL en GitHub Actions:** límite de 5 h por job; una fuente caída no hace fallar el ETL (solo se ve en el resumen).

## 6. Fuera de alcance

- **Sin autenticación ni perfiles persistentes:** no hay cuentas; el perfil vive en la conversación y se pierde al
  cerrarla. No se guardan datos personales de los usuarios.
- No se almacenan emails ni teléfonos de investigadores (D-13): para contactar, se enlaza la ficha oficial.
- Sin publicaciones a texto completo, patentes ni financiación detallada por grupo.
