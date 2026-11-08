# Sprint Review 1: MVP (SCRUM-20)

**Sprint:** SCRUM Sprint 1 - MVP (7–8 nov 2026) · **Entorno de la demo:** Prod, https://gpr-plum.vercel.app
**Vídeo de respaldo:** [`docs/demo/demo-sprint1.mp4`](../demo/demo-sprint1.mp4) (~1 min, grabado sobre Prod)

## Qué se ha entregado

Un buscador y asistente de grupos de investigación de la **UPV, la UV y la UC3M**, desplegado en Dev y Prod.

| Área | Resultado |
|---|---|
| Datos | 654 grupos/estructuras, 3.780 líneas, 4.534 investigadores y 4.910 pertenencias, extraídos de 3 portales respetando robots.txt. Dataset versionado e informe de calidad |
| Búsqueda | Léxica multicampo (castellano, valenciano e inglés) con filtros de universidad, ciudad y tipo |
| Asistente | Chat con Gemini: interpreta la consulta, el recomendador ordena y Gemini explica con resultados reales. Cada tarjeta lleva afinidad, explicación y fuente oficial |
| Frontend | Inicio, explorador con filtros, asistente y detalle de grupo (Next.js en Vercel) |
| Backend | FastAPI en Render (`/health`, `/search`, `/recommend`, `/chat`) sobre Supabase (PostgreSQL + pgvector) |
| Calidad | CI en cada PR (lint, 67 tests, build del frontend e imagen Docker). Benchmark de 8 consultas con métricas |
| Proceso | 46/46 tickets del sprint cerrados; registro de riesgos (R-01..R-16) y decisiones (D-01..D-21) |

### Métricas del benchmark (relevancia ≥ 1)

| Sistema | P@5 | P@10 | MRR |
|---|---|---|---|
| Búsqueda léxica (`/search`) | 0,375 | 0,237 | 0,766 |
| Asistente (Gemini + `search_concepts`) | 0,525 | 0,325 | 0,875 |

La mejora viene sobre todo de las consultas con contenido en inglés: «ciencia de datos + aviación» pasa de no
encontrar nada a tener los dos grupos relevantes de la UC3M en el top 5.

## Guion de la demo (8–10 min)

**Antes de empezar (10 min antes):** `uv run python scripts/smoke.py` (calienta Render y Vercel y comprueba que todo
responde), y dejar abierta https://gpr-plum.vercel.app.

| # | Paso | Qué decir / qué se debe ver |
|---|---|---|
| 1 | **Inicio** | Qué problema resolvemos: encontrar grupos y líneas en 3 universidades sin recorrer 3 portales distintos |
| 2 | Buscar **«robótica»** → explorador | Resultados con evidencia: líneas que encajan y campos donde coincide |
| 3 | Filtro **Universidad = UV** | El filtro cambia los resultados al momento; la URL se puede compartir |
| 4 | **Asistente** → «Busco grupos que apliquen ciencia de datos a la aviación» | Respuesta en ~4 s. Aparecen el *Aerospace Engineering Research Group* y el *GIAA* de la UC3M, cuyas fichas están **en inglés**: el asistente traduce la consulta. La búsqueda léxica no los encontraba |
| 5 | Desplegar «Ver la búsqueda realizada» | Trazabilidad: los conceptos y sinónimos que generó Gemini. El orden lo decide el recomendador, no el LLM |
| 6 | «Teledetección por satélite para prevenir incendios forestales» | Grupos de la UV (Unitat de Canvi Global, Canvi Climàtic i Riscos Meteorològics) y de la UPV |
| 7 | Seguimiento: **«¿Y solo de la UPV?»** | Entiende el contexto de la conversación y filtra por universidad |
| 8 | «Ver detalle →» en una tarjeta | Detalle de grupo: líneas, investigadores y enlace a la ficha oficial |
| 9 | Volver | La conversación se conserva |
| 10 | (Opcional) «I'm looking for cybersecurity research in 5G and IoT networks» | Consulta en inglés: *Network Technologies* (UC3M) en primera posición |

Consultas de reserva si alguna falla: «Soy oncóloga y busco socios en análisis de imagen médica para diagnosticar
cáncer» (UPV Estadística, ISIRYM y grupos de oncología de la UV) y «optimización de rutas y logística» (CIGIP de la UPV).

### Si algo falla durante la demo

| Síntoma | Qué hacer |
|---|---|
| La primera consulta tarda más de 10 s | Es el arranque en frío de Render (R-11): esperar o reproducir el vídeo |
| Respuesta sin texto de Gemini («He encontrado N grupos…») | Gemini está saturado y el chat ha degradado sin LLM (D-21). Las tarjetas siguen siendo válidas |
| Error en el frontend o en el backend | Reproducir `docs/demo/demo-sprint1.mp4` y seguir con las métricas |

## Limitaciones conocidas (para el Sprint 2)

- La interpretación del LLM varía un poco entre ejecuciones; el benchmark del asistente oscila unos ±0,05 en P@5.
- Consultas como «visión por computador + agricultura» dependen de que los grupos usen las mismas palabras.
  Siguiente paso: búsqueda semántica con embeddings (SCRUM-43/44/45) y comparativa (SCRUM-77).
- La UPV publica estructuras (institutos o departamentos), no grupos, y no publica investigadores (D-11).
- Los juicios del benchmark los anotó una sola persona con ayuda de Claude Code; conviene revisarlos en equipo.
- Plan gratuito: Render duerme el servicio (R-11) y Gemini tiene cuota (R-16).

## Cómo se regenera el material

```bash
uv run python scripts/smoke.py                                    # comprobación y calentamiento de Prod
uv run --with playwright python scripts/record_demo.py            # vídeo de respaldo (pasos 1–9)
uv run python -m evaluation.run --system lexical|concepts         # métricas
```
