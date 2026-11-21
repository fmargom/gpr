# Ficha de fuente — Dialnet CRIS (portales científicos universitarios) (SCRUM-100)

| | |
|---|---|
| **Universidades** | Varias (ver tabla). UGR, UCLM, UPM, UPCT y UA quedan fuera de este análisis (las cubren otras tareas). |
| **Portal** | "Portal de la investigación" / "Portal científico" de cada universidad sobre la plataforma **Dialnet CRIS** (Fundación Dialnet, Universidad de La Rioja) |
| **Tecnología** | Aplicación Dialnet (HTML en servidor) con **protección anti-bot común** a todos los hosts |
| **Fecha del análisis** | 2026-11-21 |
| **Decisión** | ⛔ **Descartada** por ahora: acceso automatizado bloqueado por las condiciones de uso de Dialnet. No se implementa conector. |

## Portales identificados

| Universidad | Host | Resultado de la sonda (2026-11-21) |
|---|---|---|
| Universidad de La Rioja | `investigacion.unirioja.es` | 1.ª petición 200; robots.txt bloquea explícitamente `ClaudeBot`, `GPTBot`, `dotbot`… (`Disallow: /`). Peticiones siguientes: **503 "Uuups!"** |
| Universidad de León | `portalcientifico.unileon.es` | 503 "Uuups!" (también en `/robots.txt`) |
| Universidad de Alcalá | `portalcientifico.uah.es` | 503 "Uuups!" (también en `/robots.txt`) |
| Universidad de Burgos | `investigacion.ubu.es` | 503 "Uuups!" (también en `/robots.txt`) |
| Universidad de Extremadura | `investigacion.unex.es` | Redirige a SSO (no es un portal público) |
| Universidad de Salamanca | `investigacion.usal.es` | Otra plataforma (Drupal), `/grupos` 404: no es Dialnet CRIS |
| ULPGC | `portalcientifico.ulpgc.es` | Sin respuesta |

Se hicieron menos de 20 peticiones en total, repartidas entre hosts, con el User-Agent del proyecto.

## robots.txt y condiciones de uso

- Todos los hosts Dialnet CRIS comparten el mismo control de acceso. Tras unas pocas peticiones devuelven
  **HTTP 503** con la página "¡Uuuups! Ha sobrepasado los límites de acceso utilizando Dialnet de acuerdo a las
  condiciones de uso", que indica que el acceso intensivo requiere **solicitarlo por correo a Dialnet**.
- El bloqueo afecta también a `/robots.txt`, por lo que `PoliteClient` no podría leerlo (lo trataría como
  permitido) y cada página acabaría en 503 tras los reintentos.
- El robots.txt de La Rioja (leído en la primera petición) veta expresamente a rastreadores de IA y SEO.
- La página de bloqueo ejecuta JavaScript ofuscado que registra la IP del cliente: es una medida anti-scraping
  deliberada. **No se intenta eludir** (cambio de User-Agent, cookies, proxies, etc.).

## Estructura (según documentación pública de Dialnet CRIS, no verificada)

`/grupos` (listado paginado) → `/grupos/{id}/detalle` (ficha con nombre, responsable, miembros y líneas).
No se ha podido validar el HTML ni obtener fixtures.

## Próximos pasos

1. Pedir permiso a Dialnet (dirección indicada en la página de bloqueo) explicando el uso académico y el volumen
   (~cientos de fichas por universidad, 1 petición cada ≥ 5 s).
2. Alternativa: datos abiertos/OAI-PMH de cada universidad o exportaciones institucionales.
3. Con permiso, el conector sería genérico (`connectors/dialnet_cris/`, URL base por universidad) y los códigos
   propuestos son `UNIRIOJA`, `ULE`, `UAH`, `UBU`.
