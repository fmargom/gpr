# Pesos del ranking (SCRUM-50)

Los pesos del recomendador se definen en **un único sitio**: `RankingWeights` en `backend/app/ranking.py`.
Ver también `docs/desarrollo/recomendador.md` (variables) y `docs/evaluacion/ranking-grupos-2026-11-21.md` (SCRUM-109).

## Fórmula

```
score = factor_entidad × Σ pesoᵢ · variableᵢ / Σ pesoᵢ     (solo variables aplicables con peso > 0)
```

Todas las variables valen entre 0 y 1. Si una variable no aplica (p. ej. el perfil no trae skills) o su peso es 0,
no cuenta y su peso se reparte entre las demás. Las aportaciones (`contributions`) suman el score.

## Pesos por defecto (`w-2026.11-v7`)

| Variable | Peso | Variable de entorno | Notas |
|---|---|---|---|
| `semantic` | 0,383175 | `GPR_RANK_W_SEMANTIC` | Coseno E5 reescalado (0,78–0,88 → 0–1) |
| `lexical` | 0,25545 | `GPR_RANK_W_LEXICAL` | Semántica : léxica = 3 : 2, la mejor P@5/MRR medida |
| `skills` | 0,127725 | `GPR_RANK_W_SKILLS` | Solo si el perfil trae skills |
| `location` | 0,08515 | `GPR_RANK_W_LOCATION` | Solo si el perfil indica ciudad preferida |
| `completeness` | 0 | `GPR_RANK_W_COMPLETENESS` | Fracción de descripción, área, web, acrónimo y líneas presentes. Con peso > 0 añade una consulta por petición |
| `activity` | 0,02 | `GPR_RANK_W_ACTIVITY` | Actividad investigadora reciente (SCRUM-110, ver abajo). Una consulta por petición |
| `opportunity_available` | 0,0285 | `GPR_RANK_W_OPPORTUNITY_AVAILABLE` | Oportunidades abiertas vinculadas al grupo (SCRUM-127, ver abajo). Dos consultas por petición |
| `capability_match` | 0,10 | `GPR_RANK_W_CAPABILITY_MATCH` | Encaje con las capacidades/servicios del grupo (SCRUM-128, ver abajo). `null` si el grupo no tiene capacidades |
| factor de tipo de entidad | 0,9 | `GPR_RANK_STRUCTURE_FACTOR` | Multiplica el score de institutos, departamentos y centros (1 para grupos) |

Los valores se leen al arrancar el backend (hay que reiniciarlo para cambiarlos). Un valor negativo, no numérico o un
factor > 1 hace fallar el arranque. Si algún valor difiere del de por defecto, `weights_version` se publica como
`w-2026.11-v7+custom`, así los resultados son trazables.

v7 (SCRUM-50/123) se recalibró con los datos reales de 10 universidades; el barrido de variantes y las métricas antes/después están en [evaluacion-v1.md](../evaluacion/evaluacion-v1.md).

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

## Actividad investigadora (`activity`, SCRUM-110)

Señal de que el grupo está activo, calculada en **una sola consulta** (`ACTIVITY_SQL`) para todo el lote de candidatos:

```
pub   = Σ publicaciones de los últimos 5 años  0,8^(año_actual − año) · (1 + ln(1 + min(citas, 200)) / ln(201))
proj  = Σ proyectos vigentes o terminados hace ≤ 2 años  precisión_fuente · (1 si vigente, 0,5 si ya terminó)
bruto = pub + 3 · proj          precisión_fuente = 0,7 para CORDIS (vínculos ~73 % correctos), 1 para el resto
```

- **Decaimiento**: una publicación de este año vale 1 y una de hace 4 años 0,41. Las citas solo añaden un bonus de
  hasta ×2, logarítmico y con tope (200), para que un artículo muy citado no domine.
- **Proyectos**: un proyecto vigente equivale a 3 publicaciones recientes; los de CORDIS pesan 0,7 por su menor
  precisión de enlace (`docs/fuentes/cordis.md`). Los proyectos aún no iniciados no cuentan.
- **Normalización**: percentil dentro del lote de candidatos de la consulta (no global): solo compara grupos que ya
  compiten entre sí y es robusta a la escala (unos pocos grupos con cientos de artículos no aplastan al resto). El
  grupo más activo vale 1, los empates comparten percentil y un grupo con actividad > 0 vale al menos 1/n.
- **Grupos sin datos**: si la universidad del grupo **no tiene ningún** grupo con publicaciones o proyectos (sin
  cobertura OpenAlex/CORDIS), `activity` es `null`: no aplica y su peso se reparte entre las demás variables, así que
  no se penaliza la falta de datos de la fuente. Si la universidad sí tiene cobertura y el grupo no tiene actividad,
  vale 0 (con peso 0,05 cuesta como mucho 5 puntos).
- Constantes en `ranking.py` (`ACTIVITY_*`).

**Peso 0,05**: prudente; actúa como desempate entre grupos de afinidad temática parecida sin reordenar lo que decide
la consulta. Los otros cuatro pesos se escalaron ×0,95 (sus proporciones no cambian). En la sesión de SCRUM-110 no
había acceso a la BD para medirlo. Para calibrarlo con el benchmark:

```bash
GPR_RANK_W_ACTIVITY=0 make eval        # línea base (equivale a v3)
make eval                              # 0,05 por defecto
GPR_RANK_W_ACTIVITY=0.10 make eval
```

Si 0,10 no empeora P@5/MRR frente a 0, se puede subir; si 0,05 empeora MRR, bajarlo o dejarlo a 0.

## Oportunidades abiertas (`opportunity_available`, SCRUM-127)

Vale 1 si el grupo tiene alguna oportunidad **abierta o próxima** (`status` `open`/`upcoming`, plazo no vencido)
vinculada en `opportunity_group`, con decaimiento según el plazo. Se toma la mejor oportunidad del grupo:

| Días hasta el plazo | Valor |
|---|---|
| 0–13 (muy cerca: poco margen para preparar la solicitud) | de 0,4 (cierra hoy) a 1, lineal |
| 14–120 | 1 |
| > 120 (lejana, menos accionable) | baja linealmente hasta 0,5 al llegar a ~1 año (365 días) |
| sin plazo publicado | 0,7 |

Una oportunidad `upcoming` (aún no abierta) se multiplica además por 0,8. Constantes `OPP_*` en `ranking.py`.

- **Sin datos de oportunidades**: si `opportunity_group` está vacía (no se ha ejecutado
  `make data-opportunities`), la variable es `null` para todos los grupos y su peso se reparte: no se penaliza.
  Con datos cargados, un grupo sin oportunidades abiertas vale 0.
- **Peso 0,03**: muy prudente, solo desempata (cuesta como mucho 3 puntos). Los demás pesos de v4 se escalaron ×0,97
  (sus proporciones no cambian). Para calibrarlo: `GPR_RANK_W_OPPORTUNITY_AVAILABLE=0 make eval` frente a `make eval`.
## Capacidades del grupo (`capability_match`, SCRUM-128)

Mide si lo que el grupo **sabe hacer** (capacidades de I+D, servicios científico-técnicos, patentes, software;
tabla `capability`) encaja con la consulta. Una sola consulta por petición (`gpr_capability_hits`, `db/search.sql`)
devuelve todas las capacidades de los candidatos con su similitud coseno y su rank léxico:

```
capability_match = max sobre las capacidades del grupo de max(sem, léx)
    sem = (coseno − 0,78) / (0,88 − 0,78) acotado a [0, 1]      (misma escala que `semantic`)
    léx = r / (r + 0,1)    r = ts_rank de la consulta en nombre (A) + descripción (B)
```

- **Grupo sin capacidades** (fuente que no las publica, p. ej. UC3M): `null`; la variable no aplica y su peso se
  reparte. Así no se penaliza a las universidades cuya fuente no publica oferta. Con capacidades y ninguna afín: 0.
- **Evidencia**: `evidence.capabilities` de `/recommend` y `/report` lista hasta 3 (primero las que casan por texto,
  después las de coseno ≥ 0,78) con `kind`, `score`, `match` y la `source_url` de su ficha.
- **Peso 0,05**: prudente, como `activity`; los demás pesos de v5 se escalaron ×0,95 (v6). Sin benchmark con capacidades
  cargadas en la sesión de SCRUM-128. Para calibrarlo:

```bash
GPR_RANK_W_CAPABILITY_MATCH=0 make eval    # línea base (equivale a v5)
make eval                                   # 0,05 por defecto
GPR_RANK_W_CAPABILITY_MATCH=0.10 make eval
```

Las capacidades no aportan candidatos nuevos (solo puntúan y justifican los que ya trae la búsqueda de líneas y
grupos), para no cambiar la regla de evidencia mínima de SCRUM-55.

## Feedback humano (REC-10, SCRUM-129)

Las tarjetas de recomendación del chat y del informe llevan dos botones discretos (👍/👎) que envían
`POST /feedback` con la consulta, el grupo, la valoración y la versión de pesos (`weights_version`). No se guarda
ningún dato personal.

Uso para ajustar los pesos:

1. `DATABASE_URL=... uv run python -m evaluation.feedback_report --min-votes 3` resume por versión de pesos
   (votos, 👍, 👎, aprobación) y por grupo (peor aprobación primero).
2. Los grupos con más 👎 para una misma consulta se revisan a mano: si el 👎 se explica por una variable
   (p.ej. mucha `activity` pero poca afinidad temática), es candidata a bajar de peso.
3. Las consultas con 👎 se añaden a `evaluation/benchmark.json` como casos negativos y se recalibra con
   `evaluation/run.py` como en «Calibración». Un cambio de pesos sube `WEIGHTS_BASE_VERSION`, así el informe
   compara la aprobación antes y después de cada versión.
4. El feedback es una señal débil (pocos votos, sesgo de quien vota): no se ajustan pesos automáticamente.
