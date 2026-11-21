# Ficha de fuente — UCLM · Oferta Científico-Tecnológica / grupos (SCRUM-102)

| | |
|---|---|
| **Universidad** | Universidad de Castilla-La Mancha (código `UCLM`) |
| **Portal previsto** | <https://www.uclm.es> (área de investigación, grupos y OCT) |
| **Fecha del análisis** | 2026-11-21 |
| **Estado** | **BLOQUEADO — no se implementa el conector** |

## robots.txt y acceso automatizado

Todas las peticiones del bot (`GPR-research-bot/0.1`) a los hosts de la UCLM devuelven
**HTTP 403** servido por `Microsoft-Azure-Application-Gateway/v2` con una página de
**desafío JavaScript de Azure WAF** (`challengeType: jsc`), incluido el propio `robots.txt`:

| URL | Resultado |
|---|---|
| `https://www.uclm.es/robots.txt` | 403 (desafío Azure WAF) |
| `https://www.uclm.es/es/areas/investigacion` | 403 (desafío Azure WAF) |
| `https://investigacion.uclm.es/robots.txt` | 403 |
| `https://ruidera.uclm.es/robots.txt` | 403 |
| `https://otri.uclm.es/robots.txt` | 403 |
| `https://portalcientifico.uclm.es/robots.txt` | sin respuesta (host inexistente) |

`PoliteClient` no puede leer `robots.txt`, y el sitio exige ejecutar JavaScript para
demostrar que el cliente es un navegador. Superar ese desafío (navegador headless,
suplantar el User-Agent, etc.) sería eludir una medida anti-bot explícita, y eso va contra
la política de scraping educado del proyecto. **Por eso no se scrapea la UCLM.**

## Alternativas

1. Pedir a la UCLM (Vicerrectorado de Investigación / OTRI) que permita el acceso o que facilite
   un volcado o API de sus grupos de investigación.
2. Usar fuentes abiertas agregadas (p.ej. ROR / OpenAIRE / portales autonómicos) si cubren grupos.
3. Volver a comprobarlo más adelante por si cambia la configuración del WAF.

## Datos de referencia

- ROR: <https://ror.org/05r78ng12> · Ciudad Real (sede del rectorado), Castilla-La Mancha.
