# Clasificación de las líneas por ODS (SCRUM-92)

Origen: en la Sprint Review 1 el cliente pidió ver el impacto social de cada alternativa. Cada línea de
investigación se asocia a cero, uno o varios de los 17 Objetivos de Desarrollo Sostenible.

- Código: [`pipeline/sdg.py`](../../pipeline/sdg.py) · Muestra etiquetada: [`evaluation/sdg_sample.json`](../../evaluation/sdg_sample.json)
- Columnas: `research_line.sdg smallint[]` (lista de ODS) y `research_line.sdg_scores real[]` (su puntuación, en el mismo orden).

```bash
DATABASE_URL=... uv run python -m pipeline.sdg --apply --evaluate
```

## Método

Clasificación *zero-shot* por similitud de embeddings, con el modelo de la búsqueda (D-22):

1. Cada ODS se describe con dos textos (título oficial y temas de sus metas, en castellano e inglés).
2. Similitud línea–ODS = mayor coseno entre el embedding de la línea (el que ya guardó `pipeline.embed`) y los
   textos del ODS.
3. Puntuación = **margen**: esa similitud menos la media de la línea con los 17 ODS. El modelo da cosenos
   comprimidos y una línea genérica se parece un poco a todos; el margen mide cuánto destaca un ODS.
4. Se asignan los ODS con margen ≥ **0,035**, como mucho 3. Si ninguno llega, la línea queda **sin ODS**.

## Muestra etiquetada y umbral

50 líneas elegidas al azar (semilla 92), 10 por cada franja de margen máximo (< 0,030 · 0,030–0,035 ·
0,035–0,040 · 0,040–0,050 · ≥ 0,050), para tener casos a ambos lados del umbral. Cada línea se etiquetó leyendo su
nombre, su descripción y su grupo, **sin ver la predicción**, con todos los ODS aceptables (puede no haber
ninguno). Criterio estricto para el ODS 9: solo industria, infraestructuras, telecomunicaciones o transferencia e
innovación explícitas, no «cualquier tecnología».

Precisión = ODS asignados que el etiquetado acepta / ODS asignados:

| Umbral | ODS asignados en la muestra | Correctos | Precisión | Líneas del corpus con ODS |
|---|---|---|---|---|
| 0,030 | 44 | 28 | 0,64 | 1.495 |
| **0,035** | **32** | **26** | **0,81** | **914 (24 %)** |
| 0,040 | 20 | 17 | 0,85 | 546 |
| 0,045 | 12 | 11 | 0,92 | 320 |

Con 0,035 se cumple el criterio de aceptación (precisión ≥ 0,7) con el mayor número de líneas etiquetadas.
Ponderando cada franja por su tamaño real en el corpus, la precisión estimada es 0,82. De las 35 líneas de la
muestra que tienen algún ODS en el etiquetado, 25 reciben al menos uno correcto.

Los 6 errores: tecnología genérica asignada al ODS 9 (2), «electroquímica» y «potencia» asignadas al ODS 7 (2),
historia de la medicina al ODS 3 (1) y biofísica al ODS 15 (1).

## Resultado

| ODS | Líneas | | ODS | Líneas |
|---|---|---|---|---|
| 1 Fin de la pobreza | 7 | | 10 Reducción de las desigualdades | 36 |
| 2 Hambre cero | 5 | | 11 Ciudades y comunidades sostenibles | 23 |
| 3 Salud y bienestar | 50 | | 12 Producción y consumo responsables | 28 |
| 4 Educación de calidad | 52 | | 13 Acción por el clima | 27 |
| 5 Igualdad de género | 35 | | 14 Vida submarina | 23 |
| 6 Agua limpia y saneamiento | 76 | | 15 Vida de ecosistemas terrestres | 36 |
| 7 Energía asequible y no contaminante | 146 | | 16 Paz, justicia e instituciones sólidas | 108 |
| 8 Trabajo decente y crecimiento económico | 29 | | 17 Alianzas para lograr los objetivos | 19 |
| 9 Industria, innovación e infraestructura | 284 | | **Sin ODS** | **2.865** |

Por universidad: UPV 262 de 1.121 líneas, UV 309 de 1.573 y UC3M 343 de 1.086.

## Limitaciones

- **El etiquetado lo hizo una sola persona con ayuda de Claude Code y está pendiente de revisión por el equipo**
  (igual que el benchmark de búsqueda). Cualquier cambio va en `sdg_sample.json` y sube `version`.
- 32 asignaciones evaluadas: el intervalo de confianza del 95 % de la precisión va aproximadamente de 0,64 a 0,92.
- Se optimiza la precisión, no la cobertura: los ODS 2 y 3 quedan infrarrepresentados (muchas líneas de
  alimentación y salud no superan el umbral) y el ODS 9 es el más ruidoso.
- En el informe los ODS se presentan como orientativos.
