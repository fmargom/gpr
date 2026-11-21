# Pesos del ranking (SCRUM-50)

Los pesos del recomendador se definen en **un único sitio**: `RankingWeights` en `backend/app/ranking.py`.
Ver también `docs/desarrollo/recomendador.md` (variables) y `docs/evaluacion/ranking-grupos-2026-11-21.md` (SCRUM-109).

## Fórmula

```
score = factor_entidad × Σ pesoᵢ · variableᵢ / Σ pesoᵢ     (solo variables aplicables con peso > 0)
```

Todas las variables valen entre 0 y 1. Si una variable no aplica (p. ej. el perfil no trae skills) o su peso es 0,
no cuenta y su peso se reparte entre las demás. Las aportaciones (`contributions`) suman el score.

## Pesos por defecto (`w-2026.11-v3`)

| Variable | Peso | Variable de entorno | Notas |
|---|---|---|---|
| `semantic` | 0,45 | `GPR_RANK_W_SEMANTIC` | Coseno E5 reescalado (0,78–0,88 → 0–1) |
| `lexical` | 0,30 | `GPR_RANK_W_LEXICAL` | Semántica : léxica = 3 : 2, la mejor P@5/MRR medida |
| `skills` | 0,15 | `GPR_RANK_W_SKILLS` | Solo si el perfil trae skills |
| `location` | 0,10 | `GPR_RANK_W_LOCATION` | Solo si el perfil indica ciudad preferida |
| `completeness` | 0 | `GPR_RANK_W_COMPLETENESS` | Fracción de descripción, área, web, acrónimo y líneas presentes. Con peso > 0 añade una consulta por petición |
| `activity` | 0 | `GPR_RANK_W_ACTIVITY` | Hueco para publicaciones/proyectos (SCRUM-110); aún no se calcula |
| factor de tipo de entidad | 0,85 | `GPR_RANK_STRUCTURE_FACTOR` | Multiplica el score de institutos, departamentos y centros (1 para grupos) |

Los valores se leen al arrancar el backend (hay que reiniciarlo para cambiarlos). Un valor negativo, no numérico o un
factor > 1 hace fallar el arranque. Si algún valor difiere del de por defecto, `weights_version` se publica como
`w-2026.11-v3+custom`, así los resultados son trazables.

## Qué expone `/recommend`

Cada recomendación lleva `score`, `components` (valor 0–1 de cada variable; `null` = no aplica), `contributions`
(puntos que aporta cada variable; suman `score`) y `structure_factor`. La respuesta incluye `weights`,
`weights_version` y `structure_factor`. Con esto se dibuja el gráfico de araña (`/report` ya lo usa).

## Calibración

Los valores de `semantic`/`lexical` (3 : 2) salen del benchmark de `evaluation/` (resultados en `docs/evaluacion/`:
híbrido P@5 = 0,475 · P@10 = 0,300 · MRR = 0,823) y el factor 0,85 de SCRUM-109. En la sesión de SCRUM-50 **no había
BD disponible**, así que no se ha podido medir el efecto de `completeness`: queda a 0 para no cambiar el ranking sin
evidencia. Las métricas por defecto no cambian respecto a `w-2026.11-v2` (mismos valores efectivos).

Para reproducir o recalibrar (la evaluación solo lee de la BD):

```bash
make eval                                                        # pesos por defecto
GPR_RANK_W_COMPLETENESS=0.05 uv run python -m evaluation.run --system hybrid --database-url "$DATABASE_URL"
GPR_RANK_W_SEMANTIC=0.5 GPR_RANK_W_LEXICAL=0.25 uv run python -m evaluation.run --system hybrid --database-url "$DATABASE_URL"
GPR_RANK_STRUCTURE_FACTOR=0.9 make eval-all                      # P@5/MRR + estructuras en el top-5
```

Comparar P@5, P@10 y MRR con la línea base. Si una combinación mejora sin empeorar MRR, actualizar los valores por
defecto en `RankingWeights`, subir `WEIGHTS_BASE_VERSION` y anotar aquí las métricas antes/después.
