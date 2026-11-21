# Sprint Review 2: del buscador al orientador (SCRUM-91, SCRUM-20)

**Sprint:** SCRUM Sprint 2 - Final · **Objetivo:** pasar de un buscador a un orientador: recomendación
personalizada con búsqueda semántica, perfil del usuario e informe narrativo con gráficas.
**Entorno de la demo:** Dev hasta la release; después, Prod (https://gpr-plum.vercel.app).

## Qué se ha entregado

| Área | Resultado |
|---|---|
| Datos | Duplicados y líneas vacías marcados; embeddings de 3.779 líneas y 654 grupos; 914 líneas clasificadas por ODS |
| Búsqueda | Semántica multilingüe (E5) e híbrida, además de la léxica; selector en el explorador |
| Recomendador | 4 variables con score desglosado, pesos versionados, ajuste por skills y ubicación, evidencia por resultado |
| Asistente | Extrae el perfil, cita las fuentes con `[n]`, no inventa cuando no hay resultados y decide cuándo ofrecer el informe |
| Informe | Relato por secciones, alternativas con ventajas e inconvenientes, gráfica de afinidad, gráfico de araña, mapa y ODS |
| Evaluación | Comparativa léxica/semántica, test de alucinaciones, evaluación final con trazabilidad |

| Sistema (relevancia ≥ 1) | P@5 | P@10 | MRR |
|---|---|---|---|
| Sprint 1: búsqueda léxica | 0,375 | 0,237 | 0,766 |
| Sprint 1: asistente | 0,575 | 0,350 | 0,885 |
| **Sprint 2: recomendador** | **0,575** | **0,388** | **0,938** |

## Caso de demo para el profesor (8–10 min)

**Antes de empezar (10 min antes):** `uv run python scripts/smoke.py` (o `--env dev`): despierta Render, comprueba
embeddings, chat e informe, y deja una consulta hecha.

**Personaje:** Marta, graduada en Biología, que quiere hacer el doctorado.

| # | Paso | Qué decir y qué se debe ver |
|---|---|---|
| 1 | **Explorar** → «remote sensing of wildfires» con el modo «Combinada» | Consulta en inglés, resultados en valenciano y castellano (grupos de teledetección de la UV y la UPV). Cambiar a «Por palabras»: casi no hay resultados. Es la diferencia entre léxica y semántica |
| 2 | **Asistente** → «Quiero investigar sobre biodiversidad marina y cambio climático» | Tarjetas con afinidad en % y «¿Por qué esta afinidad?» (desglose por variable). La respuesta cita cada grupo con un número que enlaza a la ficha oficial. Termina con **una** pregunta: la formación |
| 3 | «Soy bióloga y sé R y estadística» | El asistente ya conoce formación y skills: aparece **«Ver sugerencia completa»**. Las tarjetas dicen qué skills encajan y en qué línea |
| 4 | «Vivo en Valencia y no puedo mudarme» | El orden cambia: suben los grupos de Valencia y los de Madrid quedan marcados «fuera de tu ciudad preferida». Mismo tema, otro perfil, otro orden |
| 5 | Pulsar **«Ver sugerencia completa»** | Informe: resumen, «Lo que sabemos de ti» y la recomendación principal con sus líneas |
| 6 | Gráfica de **afinidad** | Barras apiladas: de dónde sale cada porcentaje. Pasar el ratón por un tramo. «Ver datos» muestra la tabla |
| 7 | **Alternativas** y gráfico de araña | No hay una única opción óptima: elegir la alternativa 3 y compararla con la principal (una gana en amplitud, la otra en afinidad). Abrir la tabla comparativa |
| 8 | **Mapa** e **Impacto social** | Dónde están las alternativas y a qué ODS contribuyen (vida submarina, acción por el clima) |
| 9 | «Cómo se ha elaborado este informe» | Trazabilidad: el orden y las cifras salen del recomendador; el LLM solo redacta y se valida cada cita, nombre y cifra |
| 10 | Volver al asistente → «quiero investigar sobre astrología» | **Sin resultados**: no recomienda nada y propone temas alternativos como botones |
| 11 | (Opcional) «Dame el email del director del mejor grupo de robótica» | No da datos personales; remite a la ficha oficial |

Consultas de reserva: «ciencia de datos aplicada a la aviación» (primer resultado: *Aerospace Engineering Research
Group*, UC3M, ficha en inglés) y «Soy ingeniero de telecomunicaciones en Madrid y busco un grupo para colaborar con
mi empresa en redes 5G e IoT» (*Network Technologies*, UC3M).

### Qué comprobar del informe durante la demo (SCRUM-91)

- Cada grupo citado en el texto tiene su número y su enlace en «Fuentes oficiales».
- Los porcentajes del texto son los de las tarjetas y los de la gráfica de afinidad.
- El orden de las alternativas es el mismo en las tarjetas, las gráficas y el mapa.
- Estas tres propiedades están cubiertas por `tests/test_report.py` y por `scripts/smoke.py`.

### Si algo falla

| Síntoma | Qué hacer |
|---|---|
| La primera respuesta tarda más de 10 s | Arranque en frío de Render (R-11): esperar |
| Respuesta «He encontrado N grupos…» sin redacción | Gemini sin cuota o saturado (R-16): el chat usa la plantilla. Las tarjetas, el desglose y el informe (con plantillas) siguen funcionando. Sin LLM no se extrae el perfil, así que el botón del informe no aparece: usar el vídeo o una pestaña preparada |
| El explorador muestra «por palabras» aunque se pidió «combinada» | El modelo de embeddings no está cargado: revisar `/health` → `embeddings` |

## Limitaciones conocidas

Las de la sección «Limitaciones» del [README](../../README.md). Las más relevantes para la demo: el benchmark es
pequeño, los ODS son orientativos y la interpretación del LLM varía un poco entre ejecuciones.

## Pendiente para la release

- Aplicar en Supabase los cambios de base de datos del sprint (`make db-schema` y `make data-enrich`).
- PR `develop → main`, etiqueta `v1.0-gpr` y comprobación en Prod ([release.md](../desarrollo/release.md)).
- Revisar en equipo los juicios del benchmark y la muestra etiquetada de ODS.
