# Ficha de fuente — UA · Grupos de investigación (SCRUM-103)

| | |
|---|---|
| **Universidad** | Universidad de Alicante (Alicante) — ROR <https://ror.org/05t8bcz72> |
| **Portal** | INNOUA (Portal de Oferta Tecnológica) — <https://innoua.ua.es/es/actividad-investigadora> + fichas de grupo en *Currículum breve* (`cvnet.cpd.ua.es`) |
| **Tecnología** | ASP.NET MVC (HTML en servidor); el personal se carga por AJAX |
| **Idiomas** | Castellano (`/es/`), valenciano (`/ca/`) e inglés (`/en/`). Se extrae `es` |
| **Fecha del análisis** | 2026-11-21 |

## robots.txt y condiciones de uso

- `https://innoua.ua.es/robots.txt`: `User-agent: * / Allow: /`.
- `https://cvnet.cpd.ua.es/robots.txt`: devuelve 404 → sin restricciones (el `PoliteClient` lo trata como permitido).
- `web.ua.es` (portal institucional de grupos) solo bloquea `/wp-admin/` para `*`; no se rastrea, solo enlaza a INNOUA.

Pie de página UA: "Condiciones de uso", "Aviso legal" y "Política de privacidad". El fragmento de personal incluye
un bloque de *checkboxes* con identificadores personales (`data-ident`, p. ej. DNI): **se ignora** y en el fixture
está redactado. No se guardan emails (D-13).

## Estructura y URLs

| Recurso | URL |
|---|---|
| Índice de sectores | `https://innoua.ua.es/es/actividad-investigadora` (10 sectores) |
| Grupos de un sector | `/es/actividad-investigadora/{sector}-{id}` (sin paginación) |
| Ficha de grupo | `https://cvnet.cpd.ua.es/curriculum-breve/grp/es/{slug}/{ID}` |
| Personal del grupo | `POST https://cvnet.cpd.ua.es/Curriculum-breve/Grp/DevuelveInvestigadores` con JSON `{"CodGrupo": ID, "idioma": "es"}` |

**ID estable:** número final de la URL de la ficha. Un grupo aparece en varios sectores → deduplicar por ID.
Descubiertos **234 grupos** (2026-11-21). Los institutos (`/es/institutos-investigacion`) quedan fuera de este conector.

## Campos

| Campo MVP | Disponible | Dónde / notas |
|---|---|---|
| Grupo / acrónimo | ✅ | `#jsTxtSitio`; acrónimo entre paréntesis al final (no siempre) |
| Área | ✅ | "Área de conocimiento" (macroárea: Ciencias Experimentales, Humanidades…) |
| Web | ⚠️ | "Web:"; a veces vacía o enlaza a la propia ficha (se descarta) |
| Descripción | ⚠️ | No hay descripción; se usa "Servicios que ofrecen" (puede faltar) |
| Líneas | ✅ | Pestaña `#lineas`: `<li><strong>nombre</strong><span>desc</span>`; descripción casi siempre vacía |
| Investigadores | ✅ | Secciones "Personal Docente e Investigador" / "Personal Investigador" → `member`, "Personal colaborador" → `collaborator`; "(Responsable)" → `director`. Colaboradores sin enlace ni ID |
| Cargo / categoría | ❌ | No publicado |
| URL oficial | ✅ | URL de la ficha |

Nombres en formato `APELLIDOS, NOMBRE` (mayúsculas) tal como los publica la fuente.

## Capacidades (SCRUM-128)

"Servicios que ofrecen" (`#capacidades`) se sigue usando como descripción del grupo y, además, se divide en
capacidades `kind = service`: una por viñeta ("* …" o " - …"). Se descartan los encabezados en mayúsculas
("ÓPTICA VISUAL") y los fragmentos de menos de 15 caracteres; si una viñeta pasa de 200 caracteres, el nombre es
su primera frase y el texto completo va a la descripción. Sin peticiones extra. Riesgo: un " - " dentro de una
frase la parte en dos.
