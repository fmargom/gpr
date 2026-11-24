# Ficha de fuente — UC3M · Research Portal (SCRUM-25)

| | |
|---|---|
| **Universidad** | Universidad Carlos III de Madrid (Getafe / Leganés / Colmenarejo / Madrid) |
| **Portal** | Research Portal — <https://researchportal.uc3m.es/> (VIVO) |
| **Fuente complementaria** | Fichas oficiales de grupo en `www.uc3m.es/ss/Satellite/GruposInvestigacion/...` |
| **Idiomas** | Inglés en el Research Portal; ES/EN en uc3m.es |
| **Fecha del análisis** | 2026-11-07 |

## robots.txt y condiciones de uso

`https://researchportal.uc3m.es/robots.txt` (plantilla VIVO):

- **Permitido:** `/display/...` (fichas de personas y organizaciones) y `/organizations`.
- **Bloqueado:** `/dataservice/` (el JSON que alimenta el listado de grupos), `/individual*` (incluye `/individuallist`), `/search/`, `/listrdf/` y `/vis*`.
- Sitemap: `https://researchportal.uc3m.es/sitemap.xml`. Solo contiene personas (~49.000 URLs `/display/inv*`), no grupos.

`https://www.uc3m.es/robots.txt` no bloquea `/ss/Satellite/GruposInvestigacion/`.

El portal publica unas **"Special conditions of use of UC3M – Research Portal"** (PDF: `/doc/ResearchPortal_SpecialConditions_20161101.pdf`). **Pendiente leerlo**: no se ha podido convertir el PDF en esta máquina.

## Estructura y URLs

| Recurso | URL |
|---|---|
| Ficha de grupo (VIVO) | `https://researchportal.uc3m.es/display/grp{N}` (p.ej. `grp2281`) |
| Ficha de investigador (VIVO) | `https://researchportal.uc3m.es/display/inv{N}` |
| Listado de grupos por área (uc3m.es) | `/ss/Satellite/GruposInvestigacion/en/ListadoCategorias/{idArea}/{Area}` (p.ej. `1371325143833/Engineering`) |
| Ficha oficial del grupo (uc3m.es) | `/ss/Satellite/GruposInvestigacion/{es|en}/Detalle/Organismo_C/{idGrupo}/{idArea}/{slug}` |

**Enumeración:** como `/dataservice` está bloqueado, el listado completo se obtiene de las páginas **ListadoCategorias** de uc3m.es, una por área (solo Engineering tiene 53 enlaces de detalle, contando ES y EN). La ficha VIVO `grp{N}` enlaza a la ficha oficial ("Official Record of the Research Group"). **Pendiente** verificar si existe el enlace inverso o si el cruce se hace por nombre.

## Campos mínimos

| Campo MVP | Disponible | Dónde / notas |
|---|---|---|
| Grupo | ✅ | Nombre (EN y ES en uc3m.es) |
| Universidad | ✅ | Implícita |
| Descripción | ❌ | Ninguna de las dos fichas tiene un texto descriptivo. Se genera a partir de las líneas o queda nula (política de nulos) |
| Líneas | ✅ | "Research Lines" / "Lines of research": solo título, sin descripción |
| Investigadores | ✅ | Lista de miembros + **Director** (rol explícito). En VIVO cada persona tiene id `inv{N}` |
| URL oficial | ✅ | Ficha oficial de uc3m.es + ficha VIVO |

**Campos extra:** área (p.ej. "Engineering"), web del grupo, email de contacto genérico (`research@uc3m.es`), departamento e instituto (enlaces `dep*` en VIVO) y publicaciones por investigador (`act*`).

## Método de extracción

**HTML estático** en las dos webs, sin JavaScript:

1. Recorrer las páginas `ListadoCategorias` de cada área en uc3m.es y obtener las fichas `Detalle`.
2. De cada ficha oficial, extraer el nombre, el área, el responsable, las líneas y los miembros.
3. Opcional: enlazar con VIVO `grp{N}` para tener ids estables de personas (`inv{N}`).

## Volumen aproximado

| Entidad | Nº |
|---|---|
| Grupos de investigación (contador VIVO, clase `UC3MResearchGroup`) | **136** |
| Departamentos / Institutos | 30 / 27 |
| Líneas | ~500–800 (**estimación grosera**: la muestra tiene 6 líneas por grupo) |
| Investigadores en VIVO (sitemap, incluye externos) | ~49.000 URLs (`inv` 1.519 · `invant` 7.634 · `invext` 40.181) |

## Riesgos y pendientes

- Sin descripción de grupo, lo que reduce la calidad de la búsqueda semántica en UC3M.
- El contenido de VIVO está en inglés.
- Pendiente: leer el PDF de condiciones especiales.

## Capacidades (SCRUM-128)

La ficha de grupo de uc3m.es usada por el conector no tiene una sección de servicios u oferta tecnológica separada de las líneas. No se cargan capacidades: `capability_match` es `null` para la UC3M y su peso se reparte (no penaliza). Pendiente revisar la oferta tecnológica de la OTRI/Parque Científico como fuente aparte.
