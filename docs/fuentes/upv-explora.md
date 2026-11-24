# Ficha de fuente — UPV · Explora I+D+i (SCRUM-22)

| | |
|---|---|
| **Universidad** | Universitat Politècnica de València (Valencia) |
| **Portal** | Explora I+D+i UPV — <https://aplicat.upv.es/exploraupv/> |
| **Tecnología** | Aplicación JSF + PrimeFaces (`buscador.xhtml`, `ficha-*`) |
| **Idiomas** | VA / ES / EN (selector en la cabecera) |
| **Fecha del análisis** | 2026-11-07 |

## robots.txt y condiciones de uso

`https://aplicat.upv.es/robots.txt`:

```
User-Agent: *
Allow: /exploraupv/*
Allow: /oportunidades-app/*
```

El rastreo de `/exploraupv/` está **permitido explícitamente**. No se ha encontrado una página de condiciones de uso propia del portal: **pendiente** revisar el aviso legal general de upv.es antes del scraping (SCRUM-31).

## Estructura y URLs

| Recurso | URL |
|---|---|
| Listado de estructuras | `/exploraupv/buscador.xhtml?tipo=estructura&reset_filters=S&search_query=` |
| Listado de líneas | `/exploraupv/buscador.xhtml?tipo=linea_investigacion&reset_filters=S&search_query=` |
| Ficha de estructura | `/exploraupv/ficha-estructura/estructura/{CODIGO}` (p.ej. `PRHLT`, `IIAMA`, `04`) |
| Líneas de una estructura | `/exploraupv/ficha-investigacion/linea_investigacion/{CODIGO}` |

**Paginación:** paginador PrimeFaces (`ui-paginator`), que funciona con peticiones POST/AJAX de JSF y `ViewState`. **No hace falta paginar**: el panel de facetas del listado ya da todos los códigos de estructura, y desde cada código se construye la URL de su ficha de líneas.

**Hallazgo importante:** Explora **no publica los ~350 grupos de I+D+i de la UPV** como entidad. La unidad que tiene líneas es la **estructura** (instituto, departamento o centro propio). Decisión D-11: en el MVP, una estructura de UPV se carga como `research_group` con `group_type` = `institute` / `department` / `centre`.

## Campos mínimos

| Campo MVP | Disponible | Dónde / notas |
|---|---|---|
| Grupo | ⚠️ Parcial | Nombre de la estructura (no del grupo de I+D+i), p.ej. "Instituto Universitario de Ingeniería del Agua y del Medio Ambiente" |
| Universidad | ✅ | Implícita (UPV) |
| Descripción | ❌ / ⚠️ | La estructura no tiene descripción propia. Se puede generar a partir de sus líneas (decidir en SCRUM-38) |
| Líneas | ✅ | "Líneas I+D+i": **ámbito** (p.ej. "CALIDAD DE AGUAS"), **título** y **descripción** |
| Investigadores | ⚠️ Parcial | La ficha muestra "investigadores: 18", sin nombres. Comprobado (SCRUM-138, 2026-11-23): no hay fichas de persona ni `tipo=investigador` en el buscador ni API JSON. Las únicas personas nominales son los **responsables científicos** de las fichas de proyecto (`ficha-proyecto/proyecto/{ID}`, `itemprop="accountablePerson"`), enlazadas desde la ficha de estructura. El conector lee los 15 proyectos más recientes de cada estructura y carga sus responsables (`role=member`, `position="Responsable científico de proyecto"`) |
| URL oficial | ✅ | URL de la ficha de la estructura + web propia (p.ej. `http://www.iiama.upv.es`) |

**Campos extra:** importe de subvenciones y de contratación del último año, principales clientes, patentes, software, servicios de I+D, spin-offs/startups, proyectos, tesis, publicaciones.

## Método de extracción

**HTML estático** (`requests` + parser). Las fichas se sirven completas en el HTML inicial, sin JavaScript. Pasos:

1. Descargar el listado `tipo=linea_investigacion` y extraer los códigos de estructura de las facetas.
2. Para cada código, descargar `ficha-estructura/estructura/{COD}` (nombre, web, cifras) y `ficha-investigacion/linea_investigacion/{COD}` (líneas).

## Volumen aproximado (contadores del portal, 2026-11-07)

| Entidad | Nº |
|---|---|
| Estructuras de investigación | **79** |
| Líneas de investigación | **1.167** |
| Proyectos / Tesis / Publicaciones (fuera del MVP) | 10.117 / 8.421 / 157.378 |

## Riesgos y pendientes

- Sin investigadores nominales, en UPV no se podrá cumplir "investigadores" como campo mínimo. Se acepta como nulo (ver política de nulos).
- Nivel de grano distinto (estructura frente a grupo) del resto de universidades. Se refleja en `group_type`.
- Pendiente: condiciones de uso generales de la UPV.

## Capacidades (SCRUM-128)

La ficha de estructura (`ficha-estructura/estructura/{COD}`) tiene un acordeón con la oferta de la estructura:

| Sección | `kind` | Detalle |
|---|---|---|
| Servicios de I+D | `service` | Enlace a `ficha-servicio/capacidad/{ID}`; se descarga para tomar la descripción (`.imc--text-lliure`) |
| Patentes | `technology` | Enlace a `ficha-tecnologia/patente_software/{ID}`; el código de solicitud ("K9103-2006 - ") se quita del nombre |
| Software | `technology` | Igual que patentes; solo nombre |
| Proyectos | — | No es una capacidad; se ignora |

Coste: 1 petición más por estructura + 1 por servicio (IIAMA: 8 servicios), siempre con el `PoliteClient`
(robots.txt permite `/exploraupv/*`). Fixtures: `tests/fixtures/upv/estructura_PRHLT.html` y `servicio_52229.html`.
