"""Optional dense embeddings via fastembed (ONNX, no torch).

Embeddings are additive: if fastembed is missing or its model can't be
downloaded, ``get_embedder()`` returns ``None`` and retrieval falls back to
BM25 alone. The model is small (bge-small-en-v1.5, ~130MB) and loaded once.
"""

from __future__ import annotations

from functools import lru_cache

import numpy as np

_MODEL = "BAAI/bge-small-en-v1.5"


class Embedder:
    def __init__(self, model_name: str = _MODEL) -> None:
        from fastembed import TextEmbedding  # imported lazily; may be absent

        self._model = TextEmbedding(model_name=model_name)

    def encode(self, texts: list[str]) -> np.ndarray:
        vecs = np.array(list(self._model.embed(texts)), dtype=np.float32)
        # L2-normalise so dot product == cosine similarity.
        norms = np.linalg.norm(vecs, axis=1, keepdims=True)
        return vecs / np.clip(norms, 1e-8, None)


@lru_cache(maxsize=1)
def get_embedder() -> Embedder | None:
    """Return a ready embedder, or None if embeddings are unavailable."""
    try:
        return Embedder()
    except Exception:  # noqa: BLE001 — any failure → degrade to BM25
        return None
