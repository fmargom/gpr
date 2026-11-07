# Conectores (SCRUM-30)

Cada universidad tiene una carpeta `connectors/<universidad>/` con tres piezas:

| Pieza | Responsabilidad | ¿Red? | Tests |
|---|---|---|---|
| `extractor.py` | Clase `<UNIV>Connector(Connector)`: `discover()` devuelve las referencias de todos los grupos; `extract(ref)` descarga y devuelve un `GroupRecord` | Sí, vía `PoliteClient` | — |
| `parser.py` | Funciones puras HTML → `dict` | No | `tests/test_parsers.py` con HTML guardado en `tests/fixtures/<univ>/` |
| `mapper.py` | `dict` parseado → `GroupRecord` | No | Ídem |

## Formato de salida común: `connectors/models.py`

`GroupRecord` (Pydantic) contiene un grupo con sus `lines: list[LineRecord]` y `researchers: list[ResearcherRecord]`. Sigue el modelo de datos MVP ([docs/modelo-datos/modelo-datos.md](../docs/modelo-datos/modelo-datos.md)):

- Valida universidad (`UPV` / `UV` / `UC3M`), `group_type`, rol y URLs (`official_url` y `source_url` obligatorias).
- Aplica la política de nulos: cadena vacía → `None`.
- Deduplica líneas por nombre y personas por id o nombre (si una persona sale dos veces, se queda el rol más fuerte).

## Cliente HTTP: `connectors/http.py` (`PoliteClient`)

- **User-Agent identificable:** `GPR-research-bot/0.1 (academic project; +https://github.com/fmargom/gpr)`.
- **robots.txt:** lo consulta para cada host y rechaza las URLs no permitidas (`RobotsDisallowed`).
- **Rate limiting:** 1 petición/s por host por defecto; 3 s para `www.uv.es` (devuelve 429 a 1/s). Si robots.txt pide un `Crawl-delay` mayor, se usa ese.
- **Reintentos** para 429/5xx/errores de red, con backoff exponencial y respetando `Retry-After`.
- **Caché en disco** del HTML (`data/cache/<fecha>/`, no se versiona), para re-parsear sin volver a descargar.

Por defecto se usa HTTPX + BeautifulSoup. Playwright solo haría falta si una fuente necesitara JavaScript, y ninguna de las tres lo necesita.

## Añadir una universidad

1. Crear `connectors/<univ>/{extractor,parser,mapper}.py` siguiendo una existente.
2. Guardar 2-3 páginas reales en `tests/fixtures/<univ>/` y escribir los tests del parser.
3. Registrar la clase en `get_connector()` (`connectors/base.py`) y el código en `GroupRecord.university_code`.
4. Añadir la universidad a `data/universities.csv`.

## Resultado del scraping inicial

Ver `data/raw/<fecha>/scrape_manifest.json` y el informe [docs/calidad/](../docs/calidad/).
