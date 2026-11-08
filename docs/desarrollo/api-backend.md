# API del backend: /search, /recommend y /chat (SCRUM-59, SCRUM-79)

Documentación interactiva: `GET /docs` (OpenAPI) en cada entorno. Errores comunes: **422** si la entrada no
es válida y **503** si la base de datos no está disponible (`{"detail": "Base de datos no disponible"}`).

| Endpoint | Para qué | LLM |
|---|---|---|
| `GET /health` | Estado: `{"status", "env", "db": "ok|error|not_configured", "llm": "configured|not_configured"}` | — |
| `GET /search` | Búsqueda léxica con filtros (explorador) | No |
| `POST /recommend` | Recomendación con evidencia a partir de un texto | No |
| `POST /chat` | Asistente conversacional | Gemini (si hay clave) |

## POST /recommend

```json
{"q": "visión por computador", "university": ["UPV"], "city": ["Valencia"], "group_type": ["group"], "limit": 5}
```

`q` de 2 a 500 caracteres; `limit` de 1 a 20 (5 por defecto). Respuesta: `{query, total, mode: "lexical", recommendations: [...]}`.

## POST /chat

```json
{"messages": [{"role": "user", "content": "Busco grupos de ciencia de datos aplicada a la aviación"}]}
```

- 1 a 20 mensajes, cada uno de 1 a 2000 caracteres, `role` `user` o `assistant`; el último debe ser del usuario.
- Respuesta: `{reply, recommendations: [...], mode: "llm" | "lexical", search_query}`.
  - `mode: "llm"`: Gemini interpretó la consulta y redactó la respuesta.
  - `mode: "lexical"`: sin LLM (no hay clave o Gemini falló); búsqueda con el texto literal y respuesta de plantilla.
  - `search_query`: lo que se pasó al recomendador, p. ej. `(ciencia de datos | data science | …) + (aviación | aviation | …)`.

### Flujo

1. **Interpretar** (Gemini, salida JSON): de 1 a 3 *conceptos* que el grupo debe cubrir a la vez (técnica + dominio),
   cada uno con sinónimos y traducciones al castellano, valenciano e inglés; filtro de universidad si el usuario lo pide;
   `on_topic: false` para saludos (no se busca).
2. **Recomendar** (SQL, sin LLM): `search_concepts` (`db/search.sql`) ordena por conceptos cubiertos, después por
   co-ocurrencia (una misma línea o el texto del grupo cubre todos) y después por intensidad (`ts_rank`).
3. **Redactar** (Gemini, texto): recibe la conversación y la lista de resultados; solo puede citar esos grupos y no
   escribe URLs (las tarjetas ya enlazan la ficha oficial).

El ranking nunca lo hace el LLM (D-20). Si Gemini falla, el chat degrada en vez de dar error (D-21).

## Recomendación (común a /recommend y /chat)

```json
{
  "group_id": 123, "group_name": "…", "acronym": null, "group_type": "group",
  "university_code": "UC3M", "university_name": "…", "city": "Madrid",
  "official_url": "https://…", "score": 2.61,
  "affinity": "alta", "explanation": "Trabaja en «Air Traffic Control (ATC)».",
  "tags": ["Air Traffic Control (ATC)"],
  "matched_fields": ["line.name"],
  "matched_lines": [{"line_id": 456, "name": "Air Traffic Control (ATC)", "score": 0.1}]
}
```

- `affinity`: relativa al mejor resultado (≥ 66 % alta, ≥ 33 % media, si no baja).
- `explanation` y `tags` salen de la evidencia (líneas y campos que coinciden), no del LLM.
- `group_id` es el id de la BD que usa `/grupos/[id]` en el frontend.

## Configuración

| Variable | Por defecto | |
|---|---|---|
| `GEMINI_API_KEY` | — | Google AI Studio. Sin ella, `/chat` funciona en modo `lexical` |
| `GEMINI_MODEL` | `gemini-3.5-flash` | |
| `GEMINI_FALLBACK_MODEL` | `gemini-3.5-flash-lite` | Se usa si el principal da 429/5xx o timeout |
| `LLM_TIMEOUT_S` | `20` | Por llamada |

La clave va en `.env` (local) y como secreto en Render (`sync: false`); nunca en el repositorio ni en el frontend.

## Evaluación

```bash
uv run python -m evaluation.run --system lexical     # /search
uv run python -m evaluation.run --system concepts    # recuperación del asistente (necesita GEMINI_API_KEY)
```

Resultados del 2026-11-08 (relevancia ≥ 1): léxica P@5 0,375 · MRR 0,766; asistente P@5 ≈ 0,50–0,53 · MRR ≈ 0,88–0,94
(la interpretación del LLM varía ligeramente entre ejecuciones; temperatura 0 en la interpretación).
