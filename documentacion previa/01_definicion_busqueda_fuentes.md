# Definición de la búsqueda de fuentes de datos para el proyecto

## Qué información estamos buscando

El objetivo del proyecto es desarrollar una plataforma de orientación en investigación capaz de recomendar a un usuario universidades, grupos, líneas de investigación, investigadores y oportunidades relacionadas con sus intereses y perfil académico.

Por ejemplo, ante una consulta como:

> “Soy estudiante de Ciencia de Datos y quiero investigar aplicaciones de inteligencia artificial en aviación”

el sistema debería ser capaz de identificar qué universidades trabajan en temas relacionados, qué grupos concretos desarrollan esa investigación, cuáles son sus líneas de trabajo, qué investigadores participan, qué proyectos tienen activos y, posteriormente, qué posibilidades existen para incorporarse mediante becas, contratos, TFG, TFM o doctorados.

Por este motivo, la búsqueda inicial de datos se ha centrado en localizar **portales universitarios públicos de investigación y transferencia**, especialmente aquellos similares a eXplora UPV.

### Qué características buscamos en estos portales

El objetivo es encontrar fuentes que permitan conocer, con el mayor nivel de detalle posible, **qué investiga realmente cada universidad y qué capacidades posee**.

Idealmente, cada fuente debería permitir obtener información sobre:

- Universidad.
- Facultades y escuelas.
- Departamentos.
- Institutos y centros de investigación.
- Grupos de investigación.
- Líneas de investigación.
- Investigadores integrantes de cada grupo.
- Responsable o investigador principal.
- Proyectos de investigación.
- Publicaciones.
- Tesis doctorales.
- Patentes.
- Software y resultados tecnológicos.
- Servicios científico-tecnológicos.
- Infraestructuras disponibles.
- Capacidades de I+D.
- Oferta tecnológica.
- Contactos y enlaces oficiales.

La información más importante para el funcionamiento del recomendador son las **líneas de investigación, grupos, capacidades e investigadores**, ya que permiten establecer la correspondencia entre los intereses del usuario y la actividad de una universidad.

## Por qué eXplora UPV es nuestro modelo de referencia

eXplora UPV resulta especialmente interesante porque relaciona diferentes elementos del ecosistema investigador de la universidad:

**Investigadores → estructuras de investigación → líneas → proyectos → publicaciones → capacidades → servicios → resultados tecnológicos.**

Por tanto, permite responder preguntas mucho más útiles para nuestro proyecto que un buscador bibliográfico convencional.

Por ejemplo, no solo podemos detectar que un investigador ha publicado sobre visión artificial, sino también que pertenece a un determinado grupo, que dicho grupo tiene una línea de investigación en visión artificial, que participa en determinados proyectos y que dispone de capacidades o servicios relacionados.

Esta estructura se aproxima mucho al modelo de información que necesita nuestro recomendador.

## Diferencia entre un portal científico tradicional y el tipo de portal que buscamos

Durante la investigación se identificaron dos grandes tipos de fuentes.

### 1. Portales científicos o CRIS

Son sistemas orientados principalmente a registrar la actividad científica de una universidad.

Normalmente contienen:

- investigadores;
- publicaciones;
- proyectos;
- tesis;
- grupos;
- producción científica.

Ejemplos son numerosos portales basados en Dialnet CRIS.

Estos datos permiten responder principalmente:

> “¿Qué ha investigado este grupo o investigador?”

Son muy útiles para conocer actividad, experiencia y producción científica.

### 2. Portales de oferta científico-tecnológica

Son especialmente interesantes para este proyecto porque describen no solo lo que se ha publicado, sino también **qué sabe hacer la universidad**.

Pueden incluir:

- líneas de investigación;
- capacidades;
- servicios tecnológicos;
- infraestructuras;
- tecnologías disponibles;
- software;
- patentes;
- resultados transferibles;
- áreas de conocimiento;
- oferta tecnológica.

Este segundo tipo permite responder:

> “¿En qué puede investigar esta universidad?”

o incluso:

> “¿Qué universidad dispone de capacidades relacionadas con mi interés?”

La combinación de ambos tipos de fuentes es mucho más potente que utilizar únicamente publicaciones científicas.

## Qué queremos construir a partir de estos datos

Queremos construir una **base de conocimiento común** en la que la información de diferentes universidades se transforme a una estructura homogénea.

Conceptualmente:

```text
Universidad
│
├── Departamento
│
├── Instituto / Centro
│
├── Grupo de investigación
│      │
│      ├── Investigadores
│      ├── Líneas de investigación
│      ├── Capacidades
│      ├── Proyectos
│      ├── Publicaciones
│      ├── Tesis
│      ├── Patentes
│      └── Servicios / tecnologías
│
└── Oportunidades
       ├── Becas
       ├── Contratos
       ├── Doctorados
       └── TFG / TFM
```

De esta forma, aunque cada universidad publique la información de manera diferente, nuestro sistema trabajaría con un modelo común.

## Qué debe poder hacer el sistema con estos datos

Una vez integrada la información, el usuario podría escribir una consulta en lenguaje natural.

Por ejemplo:

> “Estudio Ciencia de Datos y me interesa la aviación.”

El sistema debería interpretar la consulta y expandirla a conceptos científicos relacionados:

- Machine Learning.
- Artificial Intelligence.
- Air Traffic Management.
- Trajectory Prediction.
- Aircraft Operations.
- Optimisation.
- Predictive Maintenance.
- UAV.
- Computer Vision.
- Autonomous Systems.

Posteriormente buscaría estos conceptos en:

- líneas de investigación;
- descripción de grupos;
- capacidades;
- proyectos;
- publicaciones;
- oferta tecnológica.

Finalmente generaría un ranking de resultados.

Por ejemplo:

**Universidad Carlos III de Madrid**

Grupo: X

Líneas relacionadas:
- Air Traffic Management.
- Machine Learning.
- Trajectory Optimisation.

Investigadores relacionados:
- Investigador A.
- Investigador B.

Proyectos:
- Proyecto X.

Motivo de la recomendación:

> El grupo trabaja directamente en optimización de trayectorias y gestión del tráfico aéreo utilizando técnicas de aprendizaje automático, por lo que existe una elevada correspondencia con un perfil de Ciencia de Datos interesado en aviación.

## Qué universidades buscamos inicialmente

No necesitamos integrar todas las universidades españolas desde el comienzo.

Para el MVP buscamos un conjunto reducido de universidades que dispongan de fuentes suficientemente completas y, preferiblemente, distintas entre sí.

Algunas de las fuentes identificadas hasta ahora son:

- eXplora UPV.
- Oferta Científico-Tecnológica de la Universitat de València.
- Portal científico de la Universidad de Granada.
- Research Portal de la UC3M.
- Oferta Científico-Tecnológica de la UCLM.
- HUB de I+D+i de la UPM.
- Oferta Científica y Tecnológica de la UPCT.
- Portal de Oferta Tecnológica de la Universidad de Alicante.
- Portales Dialnet CRIS de distintas universidades.

La finalidad de esta selección inicial es comprobar si podemos construir un modelo común que funcione con universidades que publican sus datos de formas diferentes.

## Qué no estamos buscando todavía

También es importante delimitar el alcance.

En esta primera fase no buscamos disponer de:

- todas las universidades españolas;
- todas las publicaciones de cada universidad;
- todas las convocatorias de becas existentes;
- todos los investigadores españoles;
- una base de datos científica completa.

El objetivo inicial es demostrar que podemos responder correctamente a una necesidad concreta:

> **relacionar el perfil y los intereses de una persona con grupos y líneas de investigación reales.**

Una vez validada esta funcionalidad, se pueden incorporar progresivamente nuevas capas de información.

## Segunda fase: oportunidades de incorporación

Una vez encontrada una línea o grupo de interés surge una segunda pregunta:

> “¿Cómo puedo entrar?”

Para responderla será necesario incorporar otras fuentes diferentes de los portales científicos:

- becas;
- contratos de investigación;
- contratos predoctorales;
- plazas de doctorado;
- TFG y TFM ofertados;
- prácticas;
- convocatorias asociadas a proyectos.

Estas oportunidades pueden proceder de:

- universidades;
- EURAXESS;
- Agencia Estatal de Investigación;
- BDNS;
- programas europeos;
- convocatorias autonómicas.

Por tanto, el producto tendrá conceptualmente dos grandes capas:

### Descubrimiento científico

> ¿Dónde puedo investigar esto?

### Orientación de acceso

> ¿Cómo puedo incorporarme?

El MVP debería centrarse fundamentalmente en la primera.

## Criterio de éxito de nuestra búsqueda de datos

Consideraremos que una universidad es una buena candidata para integrarse en el proyecto cuando permita recuperar, como mínimo:

1. grupo de investigación;
2. universidad a la que pertenece;
3. descripción o área del grupo;
4. una o varias líneas de investigación;
5. investigadores asociados;
6. enlace a la fuente oficial.

Y tendrá un valor adicional si también dispone de:

7. proyectos;
8. publicaciones;
9. capacidades;
10. servicios tecnológicos;
11. patentes;
12. infraestructuras;
13. financiación;
14. oportunidades de incorporación.

Por tanto, nuestra investigación de fuentes no consiste simplemente en comprobar qué universidades tienen un portal de transparencia o investigación.

Estamos buscando **universidades cuyos datos permitan construir una representación estructurada y comparable de su actividad y capacidades de investigación**, que posteriormente pueda utilizarse para generar recomendaciones personalizadas y explicables.
