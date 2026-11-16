# Elección del modelo de embeddings (SCRUM-43) y embeddings del corpus (SCRUM-44)

Decisión **D-22**: `intfloat/multilingual-e5-small` (Sentence Transformers, 384 dimensiones, licencia MIT),
ejecutado con ONNX Runtime. Código: [`backend/app/embeddings.py`](../../backend/app/embeddings.py).

## Candidatos y resultado

Requisitos: un único modelo multilingüe (castellano, valenciano e inglés), 384 dimensiones (columna
`vector(384)`, D-12) y que quepa en el plan gratuito de Render (512 MB de RAM, sin GPU).

Búsqueda solo semántica sobre el benchmark de 8 consultas (corpus `fp32`, score de grupo = 0,7 × mejor línea +
0,3 × embedding del grupo), 2026-11-15:

| Modelo | P@5 (≥1) | P@10 (≥1) | MRR (≥1) | P@5 (=2) | MRR (=2) |
|---|---|---|---|---|---|
| **`intfloat/multilingual-e5-small`** | **0,500** | **0,337** | **0,906** | 0,314 | 0,583 |
| `sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2` | 0,425 | 0,262 | 0,565 | 0,314 | 0,564 |
| Referencia: búsqueda léxica del Sprint 1 | 0,375 | 0,237 | 0,766 | 0,200 | 0,494 |

E5 gana con claridad en MRR: el primer resultado es relevante en 7 de 8 consultas, y en la octava (Q1, aviación:
fichas en inglés y consulta en castellano) el primer relevante está en la posición 4; la léxica no lo encuentra. Los dos modelos están
registrados en `MODELS` para poder repetir la comparación.

### Cómo se puntúa un grupo

| Variante (E5) | P@5 (≥1) | MRR (≥1) |
|---|---|---|
| Solo la mejor línea | 0,450 | 0,833 |
| Solo el embedding del grupo | 0,275 | 0,693 |
| **0,7 × mejor línea + 0,3 × grupo** | **0,500** | **0,906** |
| 0,5 × mejor línea + 0,5 × grupo | 0,450 | 0,906 |
| Línea con el nombre del grupo delante | 0,375 | 0,791 |

## Ejecución sin PyTorch

| | Tamaño | Uso |
|---|---|---|
| `fp32` (`onnx/model.onnx`) | 449 MB | Una vez, en local, para el corpus (`pipeline.embed`) y los ODS (`pipeline.sdg`) |
| `quantized` (`onnx/model_qint8_avx512_vnni.onnx`) | 113 MB | Consultas en el backend; se descarga al construir la imagen Docker |

- Coseno medio entre los vectores `fp32` y `quantized` de una muestra de documentos: **0,999** (mínimo 0,998). Las
  métricas del benchmark no cambian al usar consultas cuantizadas.
- Tokenizador: el SentencePiece original del modelo. Da los mismos ids que `tokenizers` de Hugging Face en las
  3.779 líneas del corpus y ocupa ~80 MB de RAM en vez de ~400 MB.
- Memoria del contenedor con el modelo cargado: **~240 MB** de los 512 MB disponibles (medido con
  `docker run --memory=512m`). Una consulta se vectoriza en 2–5 ms en un portátil.
- La revisión de Hugging Face está fijada en el código, para que corpus y consultas salgan del mismo modelo.

## Embeddings del corpus (SCRUM-44)

```bash
uv run python -m backend.app.embeddings --download fp32
DATABASE_URL=... uv run python -m pipeline.embed        # 3.779 líneas + 654 grupos en ~35 s
```

- Texto de una línea: nombre + descripción. Texto de un grupo: nombre, sigla, área, descripción y nombres de sus líneas.
- **Todos los registros con texto tienen embedding**: 3.779 de 3.780 líneas (la que falta es «·», marcada `empty`)
  y 654 de 654 grupos.
- **No se recalculan**: cada fila guarda el modelo (`embedding_model`) y el hash del texto (`embedding_text_md5`).
  Una segunda ejecución calcula 0 filas; solo se reprocesa lo que cambia de texto o de modelo. En cada consulta
  solo se vectoriza la consulta.

## Limitaciones

- El benchmark tiene 8 consultas: las diferencias pequeñas entre variantes no son significativas.
- E5 da cosenos comprimidos (casi todo entre 0,75 y 0,90). Por eso el recomendador los reescala y no se usa un
  umbral absoluto de similitud para decidir si una consulta está fuera de dominio (ver `recomendador.md`).
