"""Local embeddings via fastembed (ONNX, no PyTorch).

The model is downloaded once on first use and cached on disk. Embedding happens
entirely locally, so retrieval adds no API cost and the benchmark stays reproducible.
"""
from __future__ import annotations

from functools import lru_cache

import numpy as np

from .config import CONFIG


@lru_cache(maxsize=1)
def _model():
    # Imported lazily so importing this module (e.g. in tests) is cheap.
    from fastembed import TextEmbedding

    return TextEmbedding(model_name=CONFIG.embed_model)


def embed(texts: list[str]) -> np.ndarray:
    """Embed a list of texts into an L2-normalised (n, dim) float32 matrix.

    Normalising to unit length means a plain dot product equals cosine similarity.
    """
    vectors = np.array(list(_model().embed(texts)), dtype=np.float32)
    norms = np.linalg.norm(vectors, axis=1, keepdims=True)
    norms[norms == 0] = 1.0
    return vectors / norms


def embed_one(text: str) -> np.ndarray:
    """Embed a single query into a normalised (dim,) vector."""
    return embed([text])[0]


def warm_up() -> None:
    """Force the model to load (and download if needed) ahead of first request."""
    embed_one("warm up")
