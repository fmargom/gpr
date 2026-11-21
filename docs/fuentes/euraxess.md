# EURAXESS — ofertas de investigación (SCRUM-106)

Análisis realizado el 2026-11-21. **Resultado: fuente descartada por ahora (bloqueada).** No se ha implementado conector.

## Qué se comprobó

| Comprobación | Resultado |
|---|---|
| `robots.txt` | `Disallow: /*?` (cualquier URL con parámetros), `*/api/*`, `*/rest/*`, `*?_format=json`. Solo se permiten explícitamente `/jobs`, `/jobs/search?page=` y `/funding/search?page=`. |
| Filtro por país (`/jobs/search?f[0]=job_country:…`) | Prohibido por `robots.txt` (`/*?`) y el servidor responde **403 "Sorry"** (WAF). |
| Paginación permitida (`/jobs/search?page=N`) | **403 "Sorry"** (WAF) con nuestro User-Agent identificable, también tras esperar 60 s y a 1 petición/5 s. Igual en `/funding/search?page=1`. |
| `/jobs/search` sin parámetros | 200, pero solo las 10 ofertas más recientes de todo el mundo, sin filtrar por España. |
| Ficha `/jobs/<id>` | 200 (HTML Drupal; título en `og:title`). |
| API / feed / RSS oficial | No hay API pública documentada (`/api/*` prohibido y 404); `/rss.xml` y `/jobs/feed` → 404/429. |
| Sitemap | `sitemap.xml` solo indexa páginas básicas, eventos y noticias: **no incluye ofertas**. |

## Conclusión

La única vía para listar ofertas de España (filtro por país o paginación) está bloqueada por el WAF o prohibida por `robots.txt`. Recorrer la portada global (10 ofertas) y descargar fichas una a una no sirve para España y forzarlo iría contra la política del sitio. Siguiendo la regla del proyecto (no saltarse bloqueos), **no se ingiere EURAXESS**.

## Alternativas propuestas (crear en Jira si se aprueban)

- Pedir acceso al servicio de datos de EURAXESS (la Comisión Europea ofrece intercambio XML de ofertas a organizaciones publicadoras) o pedir que se permita nuestro User-Agent.
- Fuentes españolas oficiales: BDNS / Sistema Nacional de Publicidad de Subvenciones (API pública), convocatorias de la AEI (FPU/FPI, Juan de la Cierva, Ramón y Cajal) y portales de empleo de las propias universidades.
- El modelo `OpportunityRecord` y el loader idempotente por `(source, url)` (tabla `opportunity`) quedan pendientes para implementarlos con la fuente que se elija.
