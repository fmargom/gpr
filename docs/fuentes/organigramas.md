# Organigramas oficiales — jerarquía de unidades (SCRUM-137)

`make data-units` (= `python -m pipeline.units`) lee las páginas oficiales de estructura de cada universidad con
el `PoliteClient` del proyecto (User-Agent `GPR-research-bot`, robots.txt, ≥ 1,5 s entre peticiones, Crawl-delay
respetado) y escribe `data/units/<CODE>.csv` (`name, type, parent_name, source_url, retrieved_at, method`).
`pipeline.load` lo carga en `organizational_unit` (padre por nombre normalizado) y vincula
`research_group.unit_id` (`parent_unit` normalizado; exacto y, si no, similitud ≥ 0,92). Etapa `units` del ETL,
antes de `load`. Informe: `python -m pipeline.units --report` → `docs/calidad/unidades-<fecha>.md`.

**Criterio:** solo se pone padre cuando la web oficial lo dice. En la mayoría de universidades españolas los
departamentos dependen de la universidad (imparten en varios centros) y los institutos universitarios del
rectorado: ahí el padre queda vacío, no se inventa.

| Univ. | Páginas usadas | Padre de los departamentos |
|---|---|---|
| UPV | `upv.es/organizacion/escuelas-facultades/index-es.html`, `.../departamentos/index-es.html`, `upv.es/courses/institutos-es.json` (datos del buscador de estructuras, tipos IUP/IUM) | No (departamentos de la UPV) |
| UV | `uv.es/uvweb/universitat/ca/directori/` facultats-escoles, departaments, instituts-investigacio-eris (se excluyen centros adscritos) | No |
| UC3M | `uc3m.es/conocenos/centros`, `uc3m.es/conocenos/departamentos` | No. Institutos: la página `investigacion/institutos…` devuelve 410; no incluidos |
| UGR | `ugr.es/universidad/organizacion/facultades-escuelas`, `.../departamentos`, `.../institutos-y-centros-de-investigacion` + ficha de cada departamento | Sí: la **Sede principal** de la ficha (si es una facultad/escuela) |
| UPM | `upm.es/UPM/Centros`, `upm.es/UPM/Departamentos` | Sí: la página agrupa los departamentos bajo su Escuela; si aparece en varias, sin padre |
| UA | `web.ua.es/es/ua-organizacion/` centros, departamentos, institutos | No |
| UNIRIOJA | `unirioja.es/facultades-escuelas-y-centros/`, `unirioja.es/departamentos/`, página de institutos del Servicio de Gestión de la Investigación | No |
| UAH | `uah.es/es/conoce-la-uah/campus-centros-y-departamentos/` facultades-y-escuelas, departamentos (Crawl-delay 60 s) | No. Institutos: no hay listado en esa sección; no incluidos |
| UBU | `ubu.es/la-universidad/organizacion/centros-y-departamentos/` facultades, departamentos, institutos | Solo los de Derecho, que la web publica dentro de la Facultad de Derecho |
| ULE | Listado de departamentos de www.unileon.es | **Manual** (`method=manual`, 26 departamentos): el robots.txt excluye a bots de IA, así que no se rastrea; una persona del equipo copió el listado público desde el navegador (2026-11-23). Sin adscripción a centros. |

**Modo manual:** un CSV con `method = manual` (curado desde un listado/PDF oficial, con su `source_url`) no se
sobrescribe al re-ejecutar el extractor.

**Limitaciones:** el texto `parent_unit` de los grupos solo lo traen hoy los portales Dialnet CRIS (UNIRIOJA, UAH,
ULE, UBU: nombre del departamento sin prefijo, a veces en mayúsculas, p.ej. `QUIMICA`); UPV vincula sus
estructuras por su propio nombre. UV, UC3M, UA, UPM y UGR no publican el departamento del grupo en la fuente
actual, por lo que sus grupos quedan sin unidad hasta que el conector lo extraiga. Los nombres de la UPM se
guardan tal como los publica la web (en mayúsculas).
