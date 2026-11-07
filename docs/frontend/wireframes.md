# Wireframes de las pantallas MVP (SCRUM-60)

Cuatro pantallas: **inicio**, **chat**, **explorador de resultados** y **detalle de grupo**.
Comparación y oportunidades quedan fuera del MVP (D-09).

> **Pendiente de validación por el equipo.** No se ha encontrado el mockup original de InvestigaES en el
> repositorio ni en Jira. Estos wireframes se basan en la descripción de los tickets SCRUM-62 a SCRUM-65 y
> en los datos que realmente tenemos (`db/create_schema.sql`). Ya están implementados en `frontend/`
> (SCRUM-61, 62, 64 y 65), salvo el chat (SCRUM-63), así que cualquier cambio se aplica directamente allí.

## Navegación

```
Inicio ──(buscar / chip)──▶ Explorador ──(Ver detalle)──▶ Detalle de grupo ──▶ Ficha oficial (externa)
  │                             ▲                                │
  └──(Asistente)──▶ Chat ───────┘ (tarjeta)                      └──(Volver a los resultados: conserva q y filtros)
```

Rutas: `/` · `/explorar?q=…&university=…&city=…&type=…&page=…` · `/grupos/[id]` · `/chat`.
El estado del explorador vive en la URL, así que se puede compartir y el botón «atrás» funciona.

## Cabecera común (todas las pantallas)

```
┌──────────────────────────────────────────────────────────────────────────┐
│ [GPR] Grupos de investigación                Inicio   Explorar  Asistente│
└──────────────────────────────────────────────────────────────────────────┘
  móvil: se oculta el texto del logo; los 3 enlaces caben en 390 px
```

## 1. Inicio (`/`, SCRUM-62)

```
┌──────────────────────────────────────────────────────────────────────────┐
│              Encuentra el grupo de investigación que buscas              │
│   Describe tu tema y te mostramos los grupos y líneas … UPV, UV y UC3M.  │
│                                                                          │
│   ┌────────────────────────────────────────────────────┐ ┌──────────┐    │
│   │ ¿Qué te gustaría investigar? Ej.: visión por …     │ │  Buscar  │    │
│   └────────────────────────────────────────────────────┘ └──────────┘    │
│                             Prueba con:                                  │
│   (Visión por computador) (Gestión del agua…) (Materiales compuestos)    │
│   (Bioinformática y genómica) (Economía digital) (Computación cuántica)  │
├──────────────────────────────────────────────────────────────────────────┤
│ ┌───────────────────┐ ┌───────────────────┐ ┌───────────────────┐        │
│ │Tres universidades,│ │Resultados         │ │Siempre con la     │        │
│ │una búsqueda       │ │explicables        │ │fuente oficial     │        │
│ └───────────────────┘ └───────────────────┘ └───────────────────┘        │
│ Nota: la UPV publica por estructura (institutos, departamentos…) (R-05)  │
└──────────────────────────────────────────────────────────────────────────┘
```

- Buscar o pulsar un chip → `/explorar?q=…`. Con el chat (SCRUM-63) la caja podrá enviar a `/chat?q=…`.
- Mínimo 2 caracteres (igual que la API).

## 2. Chat (`/chat`, SCRUM-63, pendiente: necesita `POST /chat`, SCRUM-59)

```
┌──────────────────────────────────────────────────────────────────────────┐
│                                   ┌──────────────────────────────────┐   │
│                                   │ Quiero investigar sobre visión … │ ◀ usuario
│                                   └──────────────────────────────────┘   │
│ ┌──────────────────────────────────────────────┐                         │
│ │ Te recomiendo estos grupos porque …          │ ◀ asistente             │
│ └──────────────────────────────────────────────┘                         │
│ ┌─────────────────────────────┐ ┌─────────────────────────────┐          │
│ │ UPV · Instituto   ●●●○ afín │ │ UC3M · Grupo      ●●○○ afín │ ◀ tarjetas│
│ │ Instituto de Sistemas …     │ │ Grupo de Sistemas …         │          │
│ │ [visión] [industria]        │ │ [aprendizaje automático]    │          │
│ │ Por qué: línea «Visión …»   │ │ Por qué: …                  │          │
│ │ Ver detalle →  Fuente ↗     │ │ Ver detalle →  Fuente ↗     │          │
│ └─────────────────────────────┘ └─────────────────────────────┘          │
├──────────────────────────────────────────────────────────────────────────┤
│ ┌────────────────────────────────────────────────────────┐ ┌─────────┐   │
│ │ Escribe tu mensaje…                                    │ │ Enviar  │   │
└──────────────────────────────────────────────────────────────────────────┘
```

Hoy `/chat` es un marcador que explica que el asistente llega pronto y lleva la consulta al explorador.

## 3. Explorador de resultados (`/explorar`, SCRUM-64)

```
escritorio                                              móvil (≤ 1024 px)
┌────────────┬─────────────────────────────────────┐    ┌──────────────────────┐
│ Filtros    │ [ aprendizaje automático   ][Buscar]│    │ [consulta ] [Buscar] │
│ Quitar (1) │                                     │    │ Filtros (en línea)   │
│            │ 2 resultados para «…»               │    │ ☐UPV ☐UV ☐UC3M       │
│Universidad │          Ordenados por relevancia 1–2│    │ ☐Valencia ☐Madrid   │
│ ☐ UPV      │ ┌─────────────────────────────────┐ │    │ ☐Grupo ☐Instituto …  │
│ ☐ UV       │ │ UC3M · Grupo de investigación · │ │    ├──────────────────────┤
│ ☐ UC3M     │ │ Madrid                          │ │    │ 2 resultados …       │
│Ciudad      │ │ Grupo de Sistemas Inteligentes… │ │    │ ┌──────────────────┐ │
│ ☐ Valencia │ │ Universidad Carlos III de Madrid│ │    │ │ tarjeta          │ │
│ ☑ Madrid   │ │ LÍNEAS QUE ENCAJAN              │ │    │ └──────────────────┘ │
│Tipo        │ │ [Aprendizaje automático expl.]  │ │    └──────────────────────┘
│ ☐ Grupo    │ │ Coincide en: descripción, líneas│ │
│ ☐ Instituto│ │ Ver detalle →   Fuente oficial ↗│ │
│ ☐ Depto.   │ └─────────────────────────────────┘ │
│ ☐ Centro   │ ← Anterior   Página 1 de 3  Siguiente →
└────────────┴─────────────────────────────────────┘
```

- Cada cambio de filtro actualiza la URL y vuelve a llamar a `GET /search` (`university`, `city`, `group_type`).
- Orden: el de la API (relevancia léxica). 10 resultados por página.
- Estados: esqueleto de carga; aviso de «el servidor está arrancando» si tarda más de 4 s (Render en frío,
  R-11); error con «Reintentar»; vacío con «Quitar los filtros».

## 4. Detalle de grupo (`/grupos/[id]`, SCRUM-65)

```
┌──────────────────────────────────────────────────────────────────────────┐
│ ← Volver a los resultados                                                │
│ [UC3M] [Grupo de investigación] Castellano                               │
│ Grupo de Sistemas Inteligentes y Ciencia de Datos (SICD)                 │
│ Universidad Carlos III de Madrid · Madrid                                │
│ [ Ficha oficial ↗ ]  [ Web del grupo ↗ ] (si existe y es distinta)       │
│                                                                          │
│ Resumen                                                                  │
│ Minería de datos, aprendizaje automático explicable …                    │
│ ÁREA TEMÁTICA            UNIDAD A LA QUE PERTENECE                       │
│ Tecnologías de la …      Departamento de … / «No disponible»             │
│                                                                          │
│ Líneas de investigación (3)                                              │
│ ┌──────────────────────────────────────────────────────────────────────┐ │
│ │ Aprendizaje automático explicable                                    │ │
│ │ (categoría) · descripción                                            │ │
│ └──────────────────────────────────────────────────────────────────────┘ │
│ Investigadores (3)                                                       │
│ ┌──────────────────────┐ ┌──────────────────────┐                        │
│ │ Moreno Delgado, R.   │ │ Ruiz Pérez, A.       │  dirección primero     │
│ │ Dirección · Titular  │ │ Prof. Ayudante Dra.  │                        │
│ └──────────────────────┘ └──────────────────────┘                        │
│ Datos obtenidos de researchportal.uc3m.es el 7 de noviembre de 2026.     │
└──────────────────────────────────────────────────────────────────────────┘
```

- Una sola consulta `supabase-js` con `university`, `research_line` y `group_researcher → researcher` embebidos.
- Campos vacíos: «No disponible» en cursiva, o un mensaje que explica que la fuente no lo publica
  (p. ej. institutos UPV sin investigadores). Nunca huecos en blanco.
- Id inexistente → página 404 «No encontramos este grupo». Fallo de Supabase → error con «Reintentar».
