# Ranking: grupos frente a estructuras generalistas — 2026-11-21 (SCRUM-109)

## Problema

En la evaluación final (`evaluacion-final-2026-11-16.md`) el top-5 lo dominan institutos, departamentos y centros de
la UPV (`research_group.group_type != 'group'`): 29 de los 40 puestos y el 1.º puesto en 5 de 8 consultas. VRAIN
aparece en 4 de los 8 top-5. Son estructuras amplias que casan con casi cualquier consulta y tapan a grupos concretos.

## Cambio (pesos `w-2026.11-v2`)

`score = STRUCTURE_FACTOR × Σ pesoᵢ · variableᵢ / Σ pesoᵢ`, con `STRUCTURE_FACTOR = 0,85` para estructuras y 1 para
grupos (`backend/app/ranking.py::structure_factor`/`apply_structure`). Las aportaciones se multiplican por el mismo
factor, así que siguen sumando el score; el resultado expone `structure_factor` y la explicación avisa de que es una
estructura. Las estructuras no se excluyen: si son claramente lo más afín, siguen arriba.

Alternativas descartadas por ahora:

- **Amplitud temática** (nº de líneas o dispersión de sus embeddings): requiere una consulta extra por petición o una
  columna nueva en la BD; el `group_type` ya separa casi todos los casos.
- **MMR / diversidad**: rompe la regla de que el orden sigue al score mostrado, y el problema no es redundancia
  entre resultados sino el tipo de entidad.
- **Bloque aparte de estructuras**: cambio de UI y de contrato de `/recommend`; se puede añadir encima si hace falta.

## Antes / después

No había `DATABASE_URL` disponible en esta sesión, así que **no se pudo ejecutar `evaluation.final`**. Simulación:
se aplica el factor al top-5 publicado el 2026-11-16 de cada consulta y se reordena. Es un límite inferior del
efecto: los grupos de los puestos 6.º–10.º (no publicados) también pueden entrar al top-5 tras la penalización.

| Consulta | 1.º antes | 1.º después | MRR (≥1) antes → después |
|---|---|---|---|
| Q1 · Data Science + aviación | Aerospace Engineering Research Group 73 % | igual; GIAA (grupo, relevante) sube del 5.º al 2.º | 1,00 → 1,00 |
| Q2 · IA + energía | VRAIN [instituto] 87 % | VRAIN 74 % (sigue siendo lo más afín) | 1,00 → 1,00 |
| Q3 · Visión + agricultura | Sistemes Intel·ligents i d'Altes Prestacions (UV) 61 % | igual | 0,50 → 0,50 |
| Q4 · NLP + derecho | VRAIN [instituto] 69 % | VRAIN 59 % (por delante de Justice, 52 %) | 1,00 → 1,00 |
| Q5 · Ciberseguridad + redes | Network Technologies 77 % | igual | 1,00 → 1,00 |
| Q6 · Optimización + logística | CIGIP [centro] 80 % | CIGIP 68 % (los 5 son estructuras) | 1,00 → 1,00 |
| Q7 · Imágenes + cáncer | Dpto. Estadística [departamento] 95 % | igual; el grupo de tumores sólidos (UV) sube del 4.º al 2.º | 1,00 → 1,00 |
| Q8 · Satélites + incendios | Instituto de Telecomunicación [instituto] 70 % | Grup d'Investigació en Unitat de Canvi Global (UV) 65 % | 1,00 → 1,00 |

Resumen de la simulación (solo reordenando el top-5 conocido): estructuras en el 1.º puesto 5 → 4 de 8; los grupos
concretos suben de posición en Q1, Q7 y Q8; MRR (≥1) 0,938 → 0,938 (no empeora); P@5 sin cambios por construcción.
La trazabilidad (aportaciones que suman el score) se mantiene: lo cubre `tests/test_ranking.py`.

## Cómo medirlo de verdad

Con una BD de solo lectura (no escribe nada):

```bash
git checkout mio/develop   && uv run python -m evaluation.final --database-url "$DATABASE_URL"   # antes
git checkout feature/SCRUM-109-ranking-grupos && uv run python -m evaluation.final --database-url "$DATABASE_URL"  # después
```

Comparar P@5/MRR de la última fila de la tabla 1, el nº de estructuras en los top-5 (tabla «Top-5 por consulta») y la
fila «score desglosado coherente» (debe seguir en 40/40). Si P@5 cae, ajustar `STRUCTURE_FACTOR` (0,85 → 0,9) y
subir la versión de pesos.
