# Duplicados y líneas sin texto útil (SCRUM-39)

- Código: [`pipeline/dedupe.py`](../../pipeline/dedupe.py) · Último informe: [`duplicados-2026-11-16.md`](duplicados-2026-11-16.md)
- Se ejecuta después de `pipeline.load` y antes de `pipeline.embed` (`make data-enrich` hace los tres pasos).

```bash
uv run python -m pipeline.dedupe                  # solo informa
uv run python -m pipeline.dedupe --apply --out docs/calidad/duplicados-<fecha>.md
```

## Criterio: marcar, no borrar

Los registros afectados se **marcan** en columnas nuevas; no se borran ni se fusionan. Motivos: la carga sigue
siendo idempotente (el dataset versionado no cambia), la decisión se puede revisar y deshacer, y la base de datos
la comparten Dev y Prod (R-12), así que solo se hacen cambios aditivos.

| Columna | Significado |
|---|---|
| `research_group.duplicate_of` | Id del grupo que se conserva. Un grupo marcado no entra en la búsqueda semántica ni en el recomendador |
| `researcher.duplicate_of` | Id del investigador que se conserva. Los marcados no se cuentan en el tamaño del equipo del informe |
| `research_line.quality_flags` | Lista de marcas: `empty`, `placeholder_description`, `repeated_description` |

## Reglas

| Regla | Qué detecta | Tratamiento |
|---|---|---|
| G1 | Grupos de la misma universidad con el mismo nombre (sin mayúsculas, acentos ni puntuación) o la misma ficha oficial | `duplicate_of` |
| G2 | Mismo nombre de grupo en universidades distintas | Solo informe: pueden ser grupos distintos |
| R1 | Investigadores con el mismo ORCID | `duplicate_of` |
| R2 | Investigadores de la misma universidad con las mismas palabras en el nombre en otro orden («García Osma, Beatriz» / «Beatriz García Osma») | `duplicate_of` |
| R3 | Lo mismo entre universidades distintas | Solo informe: riesgo de homónimos (R-07) |
| L1 | Línea sin texto útil: el nombre no tiene al menos 3 letras («·») | `empty`: sin embedding, fuera de la búsqueda semántica |
| L2 | Descripción de relleno («Més informació», «La descripció detallada… es troba inclosa en…») | `placeholder_description`: el embedding usa solo el nombre |
| L3 | La misma descripción en varias líneas del mismo grupo | `repeated_description`: el embedding usa solo el nombre |

Se conserva (canónico) el registro que tiene identificador externo y, a igualdad, el de `id` más bajo.
No se marca que dos grupos distintos tengan una línea con el mismo nombre («Inteligencia artificial»): es legítimo.

## Resultado sobre el dataset 2026-11-07

| | Casos |
|---|---|
| Grupos duplicados (G1, G2) | 0 |
| Investigadores con ORCID | 0: ninguna de las tres fuentes lo publica, así que R1 no se puede aplicar todavía |
| Investigadores duplicados en la misma universidad (R2) | 7, marcados |
| Mismo nombre en universidades distintas (R3) | 5, sin marcar (4 son personal de la UC3M que la UV lista como colaborador externo) |
| Líneas sin texto útil (L1) | 1 |
| Descripciones de relleno (L2) | 8 |
| Descripciones repetidas en el grupo (L3) | 10 |

El dataset tiene pocos duplicados porque `build_dataset` ya exige claves únicas (D-16). Los que quedan vienen
de cómo la UV escribe el nombre del personal externo.
