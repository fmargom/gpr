# Ficha de fuente — UPM · HUB Digital de Innovación (SCRUM-102)

| | |
|---|---|
| **Universidad** | Universidad Politécnica de Madrid (Madrid) |
| **Portal** | HUB Digital de Innovación — <https://www.upm.es/recursosidi/estructura/grupo-de-investigacion/> |
| **Tecnología** | WordPress + WooCommerce + Pods; API REST pública (`/recursosidi/wp-json/`) |
| **Idiomas** | Castellano e inglés (Polylang); se extrae `lang=es` |
| **Fecha del análisis** | 2026-11-21 |

## robots.txt y condiciones de uso

`https://www.upm.es/robots.txt` es `User-agent: * / Disallow:` (**sin restricciones**). Los datos de contacto (`email`, `telefono`) **no se guardan** (decisión D-13).

## Fuentes descartadas

- **Portal Científico UPM** (`portalcientifico.upm.es`, iMarina): el listado de grupos se carga por JS desde endpoints PHP que devuelven 500 sin sesión del navegador. No se intenta saltar.
- **Listado HTML del HUB**: el bloque de resultados llega vacío/roto en el HTML servido.
- **Observatorio I+D+i** (`/observatorio/vi/`): página de error.

## Estructura y URLs

Cada grupo, centro o instituto es un término de la taxonomía `donde`:

| Recurso | URL |
|---|---|
| Listado paginado (100/pág.) | `/recursosidi/wp-json/wp/v2/donde?per_page=100&lang=es&page={n}&_fields=id,name,slug,link,lang,id_grupo_portal,acronimo,resumen,descripcion,responsable,lineas,pagina_web` |
| Ficha pública (URL oficial) | `/recursosidi/map/{slug}/` |

`_fields` es imprescindible: sin él, `areas` y `palabras_clave` incrustan objetos WP completos (~13 MB por página). El filtrado anidado (`areas.name`) no funciona, así que **área y palabras clave no se extraen**.

**ID estable:** `id` del término WP (`external_id`). También existe `id_grupo_portal` (id del Portal Científico). El término `UPM` (`id_grupo_portal = 000`) es una plantilla con valores de relleno y se descarta.

## Campos

| Campo MVP | Disponible | Notas |
|---|---|---|
| Grupo | ✅ | `name` + `acronimo` |
| Tipo | ✅ (heurístico) | Nombre empieza por "Centro" → `centre`, "Instituto" → `institute`, resto `group` |
| Descripción | Parcial (119/265) | `descripcion` (HTML) o, si falta, `resumen` |
| Líneas | ✅ (238/265) | `lineas`: texto, una línea por renglón; solo nombre |
| Investigadores | Solo responsable (235) | `responsable` → rol `director`; no hay miembros |
| Web | 162/265 | `pagina_web` |
| URL oficial | ✅ | `link` (`/recursosidi/map/{slug}/`) |

**Faltan:** miembros, descripción de cada línea, área temática, palabras clave.

## Volumen (medido el 2026-11-21)

265 entidades (≈241 grupos, 19 centros, 5 institutos), 1450 líneas, 235 responsables. Son 3 peticiones (más robots.txt).

## Capacidades (SCRUM-128)

No revisado en SCRUM-128: el conector no extrae capacidades. `capability_match` es `null` para la UPM.
