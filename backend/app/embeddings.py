"""Embeddings multilingües (SCRUM-43): un único modelo de Sentence Transformers ejecutado con ONNX Runtime.

- Modelo: ver `MODELS[DEFAULT_MODEL]` y la decisión D-22. Vectores de 384 dimensiones, normalizados (coseno).
- Sin PyTorch: `sentencepiece` + `onnxruntime` + `numpy`, para que quepa en el plan gratuito de Render (512 MB).
  El tokenizador es el SentencePiece original del modelo (XLM-R): da los mismos ids que el de Hugging Face
  `tokenizers` y ocupa ~80 MB de RAM en lugar de ~400 MB.
- Dos variantes del mismo modelo: `fp32` (referencia; se usa una sola vez para el corpus, SCRUM-44) y
  `quantized` (int8, ~118 MB; consultas en el backend, SCRUM-45).
- Los ficheros se descargan de Hugging Face con una revisión fijada:

      uv run python -m backend.app.embeddings --download quantized   # lo hace el Dockerfile
"""

from __future__ import annotations

import argparse
import logging
import os
import threading
from dataclasses import dataclass
from pathlib import Path

import httpx
import numpy as np

log = logging.getLogger("gpr.embeddings")

DIM = 384
MAX_TOKENS = 256
TOKENIZER_FILE = "sentencepiece.bpe.model"
# Ids especiales del vocabulario XLM-R (fairseq): los ids de SentencePiece van desplazados una posición.
BOS, PAD, EOS, UNK = 0, 1, 2, 3
ROOT = Path(__file__).resolve().parents[2]


@dataclass(frozen=True)
class ModelSpec:
    repo: str
    revision: str  # commit de Hugging Face: los vectores del corpus y los de las consultas salen del mismo modelo
    files: dict[str, str]  # variante -> ruta del .onnx en el repositorio
    query_prefix: str = ""
    passage_prefix: str = ""


MODELS: dict[str, ModelSpec] = {
    "multilingual-e5-small": ModelSpec(
        repo="intfloat/multilingual-e5-small",
        revision="614241f622f53c4eeff9890bdc4f31cfecc418b3",
        files={"fp32": "onnx/model.onnx", "quantized": "onnx/model_qint8_avx512_vnni.onnx"},
        query_prefix="query: ",
        passage_prefix="passage: ",
    ),
    "paraphrase-multilingual-MiniLM-L12-v2": ModelSpec(
        repo="sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2",
        revision="e8f8c211226b894fcb81acc59f3b34ba3efd5f42",
        files={"fp32": "onnx/model.onnx", "quantized": "onnx/model_quint8_avx2.onnx"},
    ),
}
DEFAULT_MODEL = "multilingual-e5-small"


def model_dir(name: str = DEFAULT_MODEL) -> Path:
    return Path(os.environ.get("GPR_MODEL_DIR") or ROOT / "models") / name


def download(name: str = DEFAULT_MODEL, variant: str = "quantized") -> Path:
    """Descarga el tokenizador y la variante pedida (idempotente). Devuelve la carpeta del modelo."""
    spec, target = MODELS[name], model_dir(name)
    target.mkdir(parents=True, exist_ok=True)
    wanted = {TOKENIZER_FILE: TOKENIZER_FILE, f"{variant}.onnx": spec.files[variant]}
    with httpx.Client(timeout=600, follow_redirects=True) as http:
        for local, remote in wanted.items():
            path = target / local
            if path.exists() and path.stat().st_size > 0:
                continue
            url = f"https://huggingface.co/{spec.repo}/resolve/{spec.revision}/{remote}"
            tmp = path.with_suffix(path.suffix + ".part")
            with http.stream("GET", url) as r:
                r.raise_for_status()
                with tmp.open("wb") as fh:
                    for chunk in r.iter_bytes(1 << 20):
                        fh.write(chunk)
            tmp.rename(path)
            log.info("Descargado %s (%.0f MB)", path, path.stat().st_size / 1e6)
    return target


class EmbeddingError(Exception):
    pass


class Embedder:
    """Codifica textos en vectores normalizados. `kind` distingue consulta y documento (prefijos de E5)."""

    def __init__(self, name: str = DEFAULT_MODEL, variant: str = "quantized", threads: int | None = None):
        import onnxruntime as ort
        import sentencepiece as spm

        self.name, self.variant, self.spec = name, variant, MODELS[name]
        folder = model_dir(name)
        onnx, tok = folder / f"{variant}.onnx", folder / TOKENIZER_FILE
        if not onnx.exists() or not tok.exists():
            raise EmbeddingError(f"Modelo no descargado en {folder} (python -m backend.app.embeddings --download)")
        self._sp = spm.SentencePieceProcessor(model_file=str(tok))
        opts = ort.SessionOptions()
        opts.log_severity_level = 3
        if threads:
            opts.intra_op_num_threads = threads
            opts.inter_op_num_threads = 1
            # Servidor con poca memoria: sin arena ni patrones, el proceso no retiene los picos de cada lote.
            opts.enable_cpu_mem_arena = False
            opts.enable_mem_pattern = False
        self._session = ort.InferenceSession(str(onnx), sess_options=opts, providers=["CPUExecutionProvider"])
        self._inputs = {i.name for i in self._session.get_inputs()}
        self._lock = threading.Lock()

    def tokenize(self, text: str) -> list[int]:
        """Ids del modelo: <s> + piezas (truncadas a MAX_TOKENS) + </s>. Los espacios se normalizan antes."""
        pieces = self._sp.encode(" ".join(text.split()))
        return [BOS, *[p + 1 if p else UNK for p in pieces][: MAX_TOKENS - 2], EOS]

    def encode(self, texts: list[str], kind: str = "passage", batch_size: int = 32) -> np.ndarray:
        prefix = self.spec.query_prefix if kind == "query" else self.spec.passage_prefix
        out = np.zeros((len(texts), DIM), dtype=np.float32)
        order = sorted(range(len(texts)), key=lambda i: len(texts[i]))  # lotes de longitud parecida
        for start in range(0, len(order), batch_size):
            idx = order[start : start + batch_size]
            tokens = [self.tokenize(prefix + texts[i]) for i in idx]
            width = max(len(t) for t in tokens)
            ids = np.array([t + [PAD] * (width - len(t)) for t in tokens], dtype=np.int64)
            mask = (ids != PAD).astype(np.int64)
            feed = {"input_ids": ids, "attention_mask": mask}
            if "token_type_ids" in self._inputs:
                feed["token_type_ids"] = np.zeros_like(ids)
            with self._lock:
                hidden = self._session.run(None, feed)[0]
            m = mask[:, :, None].astype(np.float32)
            pooled = (hidden * m).sum(axis=1) / np.clip(m.sum(axis=1), 1e-9, None)  # mean pooling
            out[idx] = pooled / np.clip(np.linalg.norm(pooled, axis=1, keepdims=True), 1e-12, None)
        return out

    def encode_query(self, text: str) -> list[float]:
        return self.encode([text], kind="query")[0].tolist()


class EmbeddingService:
    """Carga perezosa del modelo para la app: se empieza a cargar al arrancar (en segundo plano, para no
    retrasar /health) y `get()` espera a que termine. Si falla, devuelve None y el backend sigue sin semántica."""

    def __init__(self, enabled: bool = True, threads: int | None = 1, embedder: Embedder | None = None):
        self._embedder = embedder
        self.state = "ready" if embedder is not None else "loading" if enabled else "disabled"
        self._threads = threads
        self._lock = threading.Lock()

    def warm_up(self) -> None:
        if self.state == "loading":
            threading.Thread(target=self.get, name="embeddings-load", daemon=True).start()

    def get(self) -> Embedder | None:
        if self.state in ("ready", "disabled", "error"):
            return self._embedder
        with self._lock:
            if self.state == "loading":
                try:
                    self._embedder = Embedder(threads=self._threads)
                    self.state = "ready"
                except Exception as exc:  # modelo no descargado, memoria, etc.
                    log.warning("Embeddings no disponibles: %s", exc)
                    self.state = "error"
        return self._embedder


def to_pgvector(vec) -> str:
    """Literal de pgvector: '[0.1,0.2,...]' (se pasa como texto y se convierte con ::vector)."""
    return "[" + ",".join(f"{float(x):.6f}" for x in vec) + "]"


def main(argv: list[str] | None = None) -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--download", choices=["quantized", "fp32"], required=True)
    ap.add_argument("--model", default=DEFAULT_MODEL, choices=sorted(MODELS))
    args = ap.parse_args(argv)
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    print(download(args.model, args.download))


if __name__ == "__main__":
    main()
