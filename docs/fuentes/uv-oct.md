# Ficha de fuente — UV · Oferta Científico-Tecnológica (SCRUM-23)

| | |
|---|---|
| **Universidad** | Universitat de València (Valencia) |
| **Portal** | OCT UV — <https://www.uv.es/oferta-cientific-tecnologica/ca/oct-uv/presentacio.html> |
| **Tecnología** | CMS FatWire/WebCenter Sites (HTML generado en servidor) |
| **Idiomas** | Valenciano (`/ca/`), castellano (`/es/`, ruta `oferta-cientifico-tecnologica`) e inglés |
| **Fecha del análisis** | 2026-11-07 |

## robots.txt y condiciones de uso

`https://www.uv.es/robots.txt` **no restringe** `/oferta-cientific-tecnologica/`. Solo bloquea rutas como `/cgi-bin/`, `/fatwireed/`, `*rendermode=` o `/vcard/`. Hay que evitar las URLs con `rendermode=`.

El pie de página enlaza a "Avís legal" y a "Política de privacitat". **Pendiente** revisarlos antes del scraping (SCRUM-32). Las fichas incluyen **emails** de los investigadores: no se almacenan (decisión D-13).

## Estructura y URLs

El catálogo se organiza en **6 áreas temáticas → 37 subáreas**, con 6 tipos de contenido: capacidades, líneas, grupos, recursos, proyectos y resultados.

| Recurso | URL |
|---|---|
| Índice de grupos | `/oferta-cientific-tecnologica/ca/grups-investigacio.html` |
| Grupos de una subárea | `/oferta-cientific-tecnologica/ca/grups-investigacio/{area}/{subarea}.html` |
| Ficha de grupo | `.../grups-investigacio/{area}/{subarea}/{slug}-1286222585007/GrupsInves.html?id={ID}` |
| Líneas | `/oferta-cientific-tecnologica/ca/linies-investigacio/{area}/{subarea}.html` |

**Paginación:** no hay. Cada página de subárea lista todos sus grupos con un resumen y un enlace "Veure fitxa".
**ID estable:** el parámetro `id` de la ficha (p.ej. `1286263401233`). Un mismo grupo aparece en **varias subáreas**, así que hay que deduplicar por `id`.

## Campos mínimos

| Campo MVP | Disponible | Dónde / notas |
|---|---|---|
| Grupo | ✅ | Nombre + acrónimo ("Grup Interacció humà-robot - HRI") |
| Universidad | ✅ | Implícita (UV) |
| Descripción | ✅ | Sección "Descripció" (texto largo) |
| Líneas | ✅ | Sección "Línies d'investigació": título + descripción |
| Investigadores | ✅ | "Direcció" y "Col·laboradors/es": nombre, categoría, cargo (+ email, que **no** se guarda) |
| URL oficial | ✅ | URL de la ficha `GrupsInves.html?id=…` |

**Campos extra:** "Objectius CT" (objetivos de transferencia), producción científica por investigador (publicaciones con revista, año e ISSN), área y subárea temática, recursos, proyectos y resultados.

## Idioma

Comprobado: la versión `/ca/` muestra **descripciones en valenciano** y algunas líneas en inglés. Existe la versión `/es/` del portal, pero **no se ha verificado** si el contenido de las fichas está traducido o es el mismo texto. Recomendación: extraer la versión `/ca/` (la canónica), guardar `language` por registro y confiar en el modelo de embeddings multilingüe (D-12).

## Método de extracción

**HTML estático** (`requests` + parser), sin JavaScript:

1. Del índice, obtener las 6 áreas → 37 subáreas.
2. De cada subárea, obtener los `id` de grupo y deduplicarlos.
3. Descargar cada ficha y extraer descripción, líneas, dirección y colaboradores.

Unas 490 peticiones en total; con 1 petición/s, unos 8 minutos.

## Volumen aproximado (medido el 2026-11-07)

| Entidad | Nº |
|---|---|
| Subáreas | **37** |
| Grupos únicos (deduplicados por `id`) | **451** |
| Líneas | ~1.000–1.400 (**estimación**: la ficha de muestra tiene 2 líneas; falta medirlo en el scraping) |

## Riesgos y pendientes

- Contenido mezclado en valenciano, castellano e inglés.
- Datos personales (emails) en las fichas: se descartan en el parser.
- Pendiente: aviso legal de la UV.

## Capacidades (SCRUM-128)

- La ficha de grupo trae la sección **"Objectius CT"** (objetivos de transferencia de conocimiento): una lista de
  lo que el grupo ofrece hacer. Cada `<li>` se carga como capacidad `kind = capability`, sin descripción y con la
  URL de la ficha del grupo como `source_url`. Coste: ninguna petición extra.
- El portal tiene además un catálogo propio de **Capacitats** (`/ca/capacitats/{area}/{subarea}.html` →
  `OCTCapacitat.html?id=…`), por subárea y no por grupo. Enlazarlo con los grupos exige descargar cada ficha de
  capacidad (cientos de peticiones a 3 s/petición en uv.es) y no se ha hecho en SCRUM-128; queda como mejora.
