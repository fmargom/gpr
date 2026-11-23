# Informe de definición y planificación del proyecto

## Sistema inteligente conversacional de orientación en investigación universitaria

**Asignatura:** Gestión de Proyectos  
**Metodología:** Scrum / enfoque ágil aplicado a Ciencia de Datos  
**Fecha de análisis de fuentes:** 6 de octubre de 2026

## 1. Resumen ejecutivo

El proyecto consiste en desarrollar un **sistema inteligente conversacional de orientación en investigación universitaria**.

El usuario podrá describir en lenguaje natural su formación, conocimientos e intereses. El sistema analizará dicho perfil y recomendará:

- áreas de investigación relacionadas;
- líneas de investigación;
- grupos de investigación;
- universidades;
- investigadores;
- proyectos;
- publicaciones relevantes;
- y, en una fase posterior, oportunidades de incorporación como becas, contratos, TFG, TFM o doctorados.

Ejemplo:

> “Estudio Ciencia de Datos, sé Python y machine learning y me gustaría investigar aplicaciones relacionadas con aviación.”

El sistema no debería limitarse a devolver una respuesta generada por un LLM. Debería consultar una base de conocimiento construida a partir de información verificable y responder, por ejemplo:

**Universidad X**  
**Grupo:** Grupo de Operaciones Aeroespaciales  
**Líneas relacionadas:** predicción de trayectorias, gestión del tráfico aéreo y optimización.  
**Investigadores relacionados:** A, B y C.  
**Proyectos relacionados:** X e Y.  
**Motivo de la recomendación:** las técnicas de aprendizaje automático y análisis de datos que conoce el usuario tienen aplicación directa en las líneas desarrolladas por el grupo.  
**Fuente:** portal oficial de la universidad.

Por tanto, el chatbot constituye la **interfaz conversacional del producto**, pero el producto real incluye una capa de datos, normalización, recuperación de información, recomendación, trazabilidad y evaluación.

## 2. Problema que se pretende resolver

Actualmente una persona interesada en iniciarse en investigación se enfrenta a una gran fragmentación de la información.

Una universidad puede publicar sus líneas de investigación en una plataforma; sus publicaciones en otra; las oportunidades de financiación en otra; los contratos en una página de recursos humanos y los proyectos europeos en bases externas.

Además existe un problema semántico.

Un estudiante puede expresar:

> “Quiero investigar IA aplicada a aviones.”

Mientras que los investigadores utilizan conceptos como:

- Air Traffic Management;
- trajectory prediction;
- aircraft operations;
- predictive maintenance;
- flight efficiency;
- autonomous aerial systems;
- UAV;
- optimisation;
- computer vision.

Por tanto, el problema no consiste únicamente en localizar documentos. El sistema debe **comprender el interés del usuario, relacionarlo con conceptos científicos y localizar entidades de investigación compatibles**.

## 3. Product Goal

> **Desarrollar un sistema inteligente de orientación que permita a estudiantes y futuros investigadores descubrir grupos, líneas, investigadores y oportunidades de investigación compatibles con su perfil e intereses mediante información procedente de fuentes verificables.**

## 4. Principios de gestión

El proyecto encaja especialmente bien con un enfoque ágil porque existe una incertidumbre considerable sobre:

- disponibilidad de datos;
- heterogeneidad entre universidades;
- calidad de las líneas de investigación;
- facilidad de extracción;
- funcionamiento de la búsqueda semántica;
- criterios del ranking;
- utilidad de las recomendaciones;
- disponibilidad de becas.

Por tanto, no conviene intentar especificarlo todo desde el primer día.

## 5. Usuario principal

### Persona primaria

**Perfil:** estudiante de últimos cursos de grado o máster.

**Necesidad:** quiere iniciarse en investigación pero desconoce qué universidades, grupos o líneas son compatibles con sus intereses.

**Información disponible:**

- titulación;
- nivel académico;
- conocimientos;
- tecnologías conocidas;
- intereses;
- ubicación;
- movilidad;
- objetivo.

Ejemplo:

**Titulación:** Ciencia de Datos  
**Nivel:** 4.º de grado  
**Skills:** Python, pandas, machine learning, deep learning  
**Intereses:** aviación  
**Localización:** España  
**Movilidad:** sí  
**Objetivo:** TFG / iniciación en investigación

## 6. Stakeholders

| Stakeholder | Interés |
|---|---|
| Estudiante | Encontrar investigación compatible |
| Estudiante de máster | Encontrar TFM o grupos |
| Futuro doctorando | Encontrar grupos y financiación |
| Investigador | Dar visibilidad a su investigación |
| Grupo de investigación | Captar perfiles adecuados |
| Universidad | Visibilizar capacidades científicas |
| Oficina de transferencia | Difundir capacidades |
| Equipo del proyecto | Construir un producto gestionable |
| Profesorado de GPR | Evaluar metodología y gestión |

## 7. Necesidades funcionales

- Introducir perfil académico.
- Introducir intereses.
- Interpretar semánticamente la consulta.
- Descubrir líneas de investigación.
- Descubrir grupos.
- Identificar universidades.
- Identificar investigadores.
- Mostrar proyectos.
- Mostrar publicaciones.
- Ordenar resultados.
- Explicar el ranking.
- Mantener trazabilidad.
- Permitir conversación.
- Comparar resultados.
- Mostrar oportunidades en una fase posterior.

## 8. Fuera del MVP

El primer MVP no necesita:

- todas las universidades españolas;
- universidades internacionales;
- todos los investigadores;
- todas las publicaciones;
- todas las becas;
- aplicación móvil;
- autenticación;
- notificaciones;
- perfiles persistentes;
- red social;
- ranking científico absoluto de universidades.

## 9. MVP

La pregunta que debería poder responder el primer incremento es:

> **“Dado un interés de investigación, ¿qué líneas y grupos de varias universidades españolas están relacionados y por qué?”**

Salida mínima:

1. universidad;
2. grupo;
3. línea de investigación;
4. investigador/responsable si está disponible;
5. descripción;
6. grado de coincidencia;
7. explicación;
8. URL oficial.

## 10. Fuentes universitarias prioritarias

- eXplora UPV.
- Oferta Científico-Tecnológica UV.
- Portal de Investigación UGR.
- Research Portal UC3M.
- Posteriormente UCLM, UPM, UPCT, UA y otros portales CRIS.

## 11. Modelo de datos

### University

```text
university_id
name
official_name
acronym
city
country
ror_id
website
source_url
```

### OrganizationalUnit

```text
unit_id
university_id
name
type
parent_unit_id
source_url
```

### ResearchGroup

```text
group_id
university_id
unit_id
name
acronym
description
website
contact_email
source_url
```

### ResearchLine

```text
line_id
group_id
name
description
keywords
source_url
```

### Researcher

```text
researcher_id
name
group_id
role
orcid
openalex_id
profile_url
```

### Capability

```text
capability_id
group_id
name
description
```

### Project

```text
project_id
title
description
start_date
end_date
funder
funding
cordis_id
source_url
```

### Publication

```text
publication_id
title
year
doi
openalex_id
topics
```

### Opportunity

```text
opportunity_id
title
type
organization
description
eligibility
deadline
status
source_url
```

### SourceRecord

```text
source_record_id
entity_type
entity_id
source_name
source_url
retrieved_at
source_updated_at
raw_hash
```

## 12. Tareas de modelado

- MODEL-01 definir entidades.
- MODEL-02 definir claves primarias.
- MODEL-03 definir relaciones.
- MODEL-04 definir cardinalidad Universidad–Departamento.
- MODEL-05 definir Universidad–Grupo.
- MODEL-06 definir Grupo–Línea.
- MODEL-07 definir Grupo–Investigador.
- MODEL-08 resolver investigadores multigrupo.
- MODEL-09 resolver grupos multiestructura.
- MODEL-10 definir procedencia.
- MODEL-11 definir política de nulos.
- MODEL-12 crear diagrama ER.
- MODEL-13 crear esquema SQL.
- MODEL-14 crear datos sintéticos.
- MODEL-15 validar con UPV.
- MODEL-16 validar con UV.
- MODEL-17 validar con UC3M.

## 13. Calidad de datos

- DQ-01 normalizar nombres de universidades.
- DQ-02 asignar identificadores ROR.
- DQ-03 detectar duplicados de grupos.
- DQ-04 normalizar investigadores.
- DQ-05 validar ORCID.
- DQ-06 validar URLs.
- DQ-07 detectar líneas vacías.
- DQ-08 detectar descripciones duplicadas.
- DQ-09 detectar idioma.
- DQ-10 limpiar HTML.
- DQ-11 normalizar espacios.
- DQ-12 normalizar fechas.
- DQ-13 marcar proyectos finalizados.
- DQ-14 verificar trazabilidad.
- DQ-15 calcular cobertura.
- DQ-16 crear informe de calidad.

## 14. Motor de búsqueda

Primero se implementará un baseline lexical:

- SEARCH-01 búsqueda por nombre de línea.
- SEARCH-02 búsqueda por descripción.
- SEARCH-03 búsqueda por grupo.
- SEARCH-04 búsqueda por capacidades.
- SEARCH-05 búsqueda multicampo.
- SEARCH-06 filtro por universidad.
- SEARCH-07 filtro geográfico.
- SEARCH-08 top-N.
- SEARCH-09 mostrar evidencia.

Después se implementará búsqueda semántica:

- SEM-01 seleccionar embeddings.
- SEM-02 representar líneas.
- SEM-03 representar grupos.
- SEM-04 representar capacidades.
- SEM-05 embedding de consulta.
- SEM-06 similitud coseno.
- SEM-07 top-5.
- SEM-08 comparar lexical vs semántico.
- SEM-09 guardar score.
- SEM-10 crear benchmark.
- SEM-11 evaluación manual.
- SEM-12 documentar errores.

## 15. Motor de recomendación

Variables candidatas:

```text
semantic_similarity
line_match
capability_match
project_match
publication_match
profile_skill_match
location_match
activity_recency
opportunity_available
```

Tareas:

- REC-01 definir variables.
- REC-02 comprobar disponibilidad.
- REC-03 ranking baseline.
- REC-04 añadir skills.
- REC-05 añadir geografía.
- REC-06 añadir actividad reciente.
- REC-07 registrar componentes.
- REC-08 generar explicación.
- REC-09 comparar rankings.
- REC-10 feedback humano.
- REC-11 ajustar pesos.
- REC-12 documentar versión.

## 16. Chatbot

Arquitectura:

```text
Usuario
   ↓
Interpretación
   ↓
Recuperación
   ↓
Ranking
   ↓
Contexto estructurado
   ↓
LLM
   ↓
Respuesta con evidencia
```

Tareas:

- CHAT-01 definir intenciones.
- CHAT-02 extraer área de interés.
- CHAT-03 extraer formación.
- CHAT-04 extraer skills.
- CHAT-05 extraer localización.
- CHAT-06 extraer movilidad.
- CHAT-07 construir consulta estructurada.
- CHAT-08 enviar consulta.
- CHAT-09 recibir resultados.
- CHAT-10 generar respuesta.
- CHAT-11 insertar fuentes.
- CHAT-12 implementar follow-up.
- CHAT-13 mantener estado.
- CHAT-14 gestionar ausencia de resultados.
- CHAT-15 gestionar fuera de dominio.
- CHAT-16 comparación.
- CHAT-17 prompts.
- CHAT-18 test de alucinaciones.

## 17. Dashboard

Elementos:

- buscador;
- perfil;
- resultados;
- filtros;
- cards;
- detalle de grupo;
- comparación;
- oportunidades.

Tareas:

- UI-01 wireframe.
- UI-02 inicio.
- UI-03 formulario de perfil.
- UI-04 caja conversacional.
- UI-05 card recomendación.
- UI-06 score.
- UI-07 explicación.
- UI-08 líneas.
- UI-09 investigadores.
- UI-10 proyectos.
- UI-11 enlaces de fuente.
- UI-12 filtro universidad.
- UI-13 filtro ciudad.
- UI-14 detalle grupo.
- UI-15 comparación.
- UI-16 loading.
- UI-17 error.
- UI-18 empty state.

## 18. Oportunidades

Tipos:

```text
scholarship
research_contract
predoctoral
phd_position
internship
TFG
TFM
hosting_offer
```

Tareas:

- OPP-01 taxonomía.
- OPP-02 muestra AEI.
- OPP-03 muestra BDNS.
- OPP-04 investigar EURAXESS.
- OPP-05 deadline.
- OPP-06 requisitos.
- OPP-07 nivel académico.
- OPP-08 ubicación.
- OPP-09 estado open/upcoming/closed.
- OPP-10 evitar cerradas.
- OPP-11 relacionar área.
- OPP-12 relacionar institución.
- OPP-13 explicar elegibilidad.
- OPP-14 mostrar incertidumbre.

## 19. Evaluación

Crear consultas como:

1. Data Science + aviación.
2. IA + energía.
3. computer vision + agricultura.
4. NLP + derecho.
5. ciberseguridad + redes.
6. optimización + logística.
7. imágenes + cáncer.
8. satélites + incendios.

Métricas:

- Precision@5.
- Precision@10.
- MRR.
- NDCG opcional.
- cobertura de líneas.
- cobertura de investigadores.
- trazabilidad.
- URLs válidas.
- duplicados.

## 20. Riesgos

| ID | Riesgo | Prob. | Impacto | Mitigación |
|---|---|---|---|---|
| R01 | Universidad sin API | Alta | Alta | Conectores alternativos |
| R02 | Restricciones de scraping | Media | Alta | Revisar condiciones |
| R03 | Datos heterogéneos | Alta | Alta | Modelo común |
| R04 | Líneas sin descripción | Alta | Media | Complementar campos |
| R05 | Investigadores duplicados | Media | Media | ORCID/OpenAlex |
| R06 | Universidades duplicadas | Baja | Alta | ROR |
| R07 | Becas desactualizadas | Alta | Alta | deadline + estado |
| R08 | LLM inventa información | Media | Alta | RAG y fuentes |
| R09 | Ranking poco útil | Media | Alta | benchmark + feedback |
| R10 | Scope creep | Alta | Alta | MoSCoW |
| R11 | Mucho frontend | Media | Media | UI mínima |
| R12 | Demasiadas universidades | Alta | Alta | 4 en MVP |
| R13 | Cambio de web | Media | Media | conectores desacoplados |
| R14 | Pocas líneas | Media | Alta | combinar fuentes |
| R15 | Mala evaluación | Media | Alta | benchmark temprano |

## 21. Epics de Jira

- EPIC-01 Product Discovery.
- EPIC-02 Data Sources.
- EPIC-03 Data Model.
- EPIC-04 University Connectors.
- EPIC-05 Data Quality.
- EPIC-06 Search.
- EPIC-07 Recommendation Engine.
- EPIC-08 Conversational Assistant.
- EPIC-09 Dashboard.
- EPIC-10 Opportunities.
- EPIC-11 Evaluation.
- EPIC-12 Documentation & Project Management.

## 22. Sprint 1

### Sprint Goal

> **Construir un primer sistema funcional capaz de recuperar y mostrar líneas y grupos de investigación reales de varias universidades en respuesta a una consulta temática.**

Sprint Backlog recomendado:

- ingesta UPV;
- ingesta UV;
- ingesta UGR;
- ingesta UC3M;
- normalización;
- base de datos;
- búsqueda textual;
- endpoints;
- interfaz mínima;
- validación de fuentes;
- benchmark inicial.

## 23. Sprint 2

### Sprint Goal

> **Transformar el buscador del Sprint 1 en un sistema de orientación personalizado, semántico y explicable mediante una interfaz conversacional.**

Elementos:

- embeddings;
- búsqueda semántica;
- perfil;
- ranking;
- explicaciones;
- chatbot;
- fuentes;
- evaluación;
- auditoría de alucinaciones.

## 24. Conclusión

No estamos desarrollando simplemente un chatbot.

Estamos desarrollando:

> **un sistema de descubrimiento y recomendación de investigación basado en datos universitarios reales cuya principal interfaz de interacción será conversacional.**

Núcleo:

```text
DATOS
+
INTEGRACIÓN
+
BÚSQUEDA SEMÁNTICA
+
RECOMENDACIÓN
+
EXPLICABILIDAD
+
CHATBOT
```

El Sprint 1 debe demostrar **descubrimiento**.

El Sprint 2 debe transformar ese descubrimiento en **orientación personalizada y conversacional**.
