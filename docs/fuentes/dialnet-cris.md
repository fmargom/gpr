# Ficha de fuente — Dialnet CRIS (portales científicos universitarios) (SCRUM-100)

| | |
|---|---|
| **Universidades** | La Rioja (`UNIRIOJA`), Alcalá (`UAH`), León (`ULE`), Burgos (`UBU`) |
| **Portal** | "Portal de la investigación" / "Portal científico" de cada universidad sobre la plataforma **Dialnet CRIS** (Fundación Dialnet) |
| **Tecnología** | HTML renderizado en servidor, sin login; mismo HTML en todos los hosts |
| **Conector** | `connectors/dialnet_cris/` (genérico: una subclase por universidad con `code` + `base_url`) |
| **Fecha del análisis** | 2026-11-21 (revisión del primer análisis del mismo día, que encontró los hosts bloqueados) |
| **Decisión** | ✅ Implementado con un ritmo conservador (≥ 5 s entre peticiones por host) |

## Cobertura (listado alfabético, 2026-11-21)

| Código | Host | Grupos activos |
|---|---|---|
| UNIRIOJA | `investigacion.unirioja.es` | 75 |
| UAH | `portalcientifico.uah.es` | 187 |
| ULE | `portalcientifico.unileon.es` | 112 |
| UBU | `investigacion.ubu.es` | 111 |

Total ≈ **485 grupos**. Por grupo: líneas (típicamente 3–10, pestaña propia), investigadores con rol
(responsable / miembro / colaborador) e id del portal, departamento y área (clasificación AEI, de aplicación o UNESCO).
Estimación: ~2.500–3.500 líneas y ~5.000 investigadores-grupo.

Descartados: Extremadura (SSO), Salamanca (no es Dialnet CRIS), ULPGC (sin respuesta).

## Páginas usadas

1. `/grupos/listado_todos_alfabetico` → tarjetas `c-grupo-card` (`#grupos-activos`): id, acrónimo, nombre.
2. `/grupos/{id}/detalle` →
   - cabecera `.grupo-nombre` (`h1` acrónimo, `h2` nombre);
   - filas `p.grupo-detalles__detalle`: *Departamento* → `parent_unit`, *Página web* (se ignora si apunta al propio portal);
   - `#grupo-detalles-descripcion` → `description` (casi siempre vacía);
   - `ul.grupo-clasificaciones` → `area` (Áreas AEI > Área de Aplicación > Área UNESCO);
   - `section#miembros` → miembros (rol "Responsable" → `director`, sin rol → `member`);
   - `section.grupo-miembros` "Colaboradores/as" → `collaborator`;
   - se ignora `#timeline-miembros-grupo` (histórico, incluye antiguos miembros).
3. `/grupos/{id}/lineas` → `section.grupo-lineas li` → `LineRecord.name`.

3 peticiones por grupo menos 1: ~2 × grupos + 1 por universidad (≈ 970 peticiones en total, ~80 min a 5 s).

## robots.txt y límites

- `User-agent: *` permite `/grupos/*/detalle` y `/grupos/*/lineas`; solo prohíbe `/resultados`, `/grupos/buscar`,
  `/investigadores/buscar`, exportaciones, etc. El conector no usa ninguna ruta prohibida. Se vetan por nombre
  rastreadores de IA/SEO (`GPTBot`, `ClaudeBot`, `dotbot`); el proyecto usa su propio User-Agent genérico
  (`GPR-research-bot`) y `PoliteClient` comprueba robots.txt en cada URL.
- Dialnet aplica un límite de acceso: si se supera devuelve **HTTP 503 "¡Uuups! Ha sobrepasado los límites de acceso"**
  (lo vio el primer análisis). Por eso el conector sube a **5 s** el intervalo mínimo de su host en `PoliteClient`
  y, ante 503, `PoliteClient` reintenta con backoff. **No se intenta eludir** el bloqueo (ni cambio de User-Agent,
  ni cookies, ni proxies). Si aparecen 503 sostenidos, se para y se pide permiso a Dialnet.
- Recomendación: ejecutar una universidad por vez (`--only UAH`) y fuera de horario lectivo.

## Calidad y limitaciones

- La interfaz puede servirse en inglés según `Accept-Language`; `PoliteClient` pide `es` y los roles se
  reconocen en ambos idiomas.
- `language` no se fija: los nombres de líneas están en español o en inglés según el grupo (lo detecta `build_dataset`).
- Los ids de grupo e investigador son del portal de cada universidad (`external_id`), estables entre ejecuciones.
- Sin descripción de grupo en la mayoría de fichas.

## Capacidades (SCRUM-128)

Las fichas de grupo revisadas (fixtures de UBU, UAH y UniRioja: descripción, líneas, miembros) no publican servicios ni oferta tecnológica. No se cargan capacidades.
