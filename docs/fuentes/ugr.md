# Ficha de fuente — UGR · Oferta I+D+i de la OTRI (SCRUM-101)

| | |
|---|---|
| **Universidad** | Universidad de Granada (Granada) |
| **Portal** | Oferta I+D+i UGR (OTRI): <https://ofertaimasd.ugr.es/> |
| **Tecnología** | CMS Merengue (Django), HTML generado en el servidor |
| **Idiomas** | Castellano (por defecto) e inglés (`?set_language=en`) |
| **Fecha del análisis** | 2026-11-21 |

## Fuentes descartadas

- **Dialnet CRIS** (`produccioncientifica.ugr.es`): responde `503` con un reto JavaScript antibots, incluso al pedir `robots.txt`. No lo esquivamos.
- **Buscador antiguo** (`investigacion.ugr.es/ugrinvestiga/static/Buscador/...`): ahora redirige a `ceprud.ugr.es` y ya no tiene fichas.

## robots.txt

`https://ofertaimasd.ugr.es/robots.txt` contiene `User-agent: *` y `Disallow:` vacío, así que **todo está permitido**. El conector usa `PoliteClient` (1 petición/s y comprobación de robots.txt). El portal no publica emails ni personas.

## Estructura y URLs

| Recurso | URL |
|---|---|
| Portada (secciones) | `/` (9 áreas PAIDI `agr`, `bio`, `cts`, `fqm`, `hum`, `rnm`, `sej`, `tep`, `tic` y unos 30 sectores) |
| Listado de grupos | `/{seccion}/grupos-de-investigacion/?page=N` (paginado, enlace `a.next`) |
| Ficha de grupo | `/{seccion}/grupos-de-investigacion/{slug}/` |
| Línea | `/{seccion}/lineas-de-investigacion/{slug}/` |

**Deduplicación:** un grupo aparece en varias secciones, así que se deduplica por `slug`. El `slug` también es el `external_id`.

## Campos

| Campo | Disponible | Notas |
|---|---|---|
| Nombre | ✅ | `h1`, con el formato "TIC-216: Nombre" |
| Código PAIDI | ⚠️ parcial | Prefijo del título; se guarda en `acronym` |
| Área | ⚠️ parcial | Se deduce del prefijo PAIDI; vale `None` si no hay código |
| Descripción | ✅ | `.contentShortDescription` (sin los párrafos de líneas) |
| Líneas | ⚠️ parcial | Solo nombre e id (slug), y solo cuando la ficha las enlaza. La descripción de cada línea está en otra página que no se descarga |
| Investigadores | ⚠️ solo responsable | El portal no publica miembros; el responsable sale de los datos abiertos de la UGR (ver abajo) |
| group_type | `group` | Todos son grupos de investigación |

## Volumen

El descubrimiento recorre solo las 9 áreas PAIDI. Los listados de sectores repiten los mismos grupos y tardan más de 30 s en responder (timeouts). El 2026-11-21 se descubrieron **328 grupos**, menos que los 613 grupos oficiales, porque el portal solo recoge los grupos con oferta de transferencia. En una muestra de 5 grupos hubo entre 2 y 18 líneas por grupo. Los títulos usan los formatos "AGR-139 Nombre" y "TIC-216: Nombre".

## Capacidades (SCRUM-128)

El portal es la propia oferta I+D+i de la OTRI: lo que publica por grupo ya se carga como líneas. No hay una lista separada de servicios o tecnologías por grupo en las fichas usadas, así que no se cargan capacidades (no se ha comprobado el catálogo de tecnologías de la OTRI).

## Investigadores: responsables desde datos abiertos UGR (SCRUM-144)

Ninguna fuente pública y permitida publica la **lista completa de miembros** de los grupos PAIDI de la UGR:

- **Oferta I+D+i** (`ofertaimasd.ugr.es`): las fichas no nombran a personas (solo un enlace de contacto).
- **SICA** (`sica2.cica.es`, Junta de Andalucía): `403`/sin respuesta desde fuera; además, solo muestra los componentes que han autorizado la cesión de datos.
- **Dialnet CRIS** (`produccioncientifica.ugr.es`): reto JavaScript antibots; no se esquiva.
- **`investigacion.ugr.es`**: solo publica normativa (PDF "Grupos_UGR.pdf" sin personas), no un directorio de grupos.
- **OpenAlex** no tiene la pertenencia a grupos PAIDI.

Lo que sí hay: el portal de datos abiertos de la UGR (`opendata.ugr.es`, dataset *investigacion*, licencia **Open Data Commons Attribution**) publica
el CSV **"PAIDI: Grupos de Investigación (2007-2013)"** (`parser.DIRECTORS_CSV_URL`) con `CODIGO, GRUPO, NOMBRE, APELLIDO1, APELLIDO2, EMAIL`
de 516 grupos. robots.txt permite `/dataset/` (prohíbe `/api/`, que no se usa) y pide `Crawl-Delay: 10`: se hace **una sola** petición por ejecución.

- El conector descarga el CSV una vez (Latin-1, sin charset declarado), normaliza el código (`TIC216` -> `TIC-216`) y añade el responsable
  como `ResearcherRecord(role="director")` al grupo con ese `acronym`. **No se guarda el email.**
- El 2026-11-24, **297 de los 328 grupos** tienen responsable; el resto no tienen código PAIDI o no aparecen en el CSV.
- **Limitación:** el CSV es de 2007-2013; algunos responsables pueden haber cambiado. Los nombres vienen en mayúsculas y a veces sin tildes
  (se pasan a "Nombre Apellido"); el casado con OpenAlex (`name+ror`) ignora tildes y mayúsculas.
- Las publicaciones del grupo serán, por tanto, las de su responsable (vía `pipeline.enrich_openalex --universities UGR`), no las de todo el grupo.
