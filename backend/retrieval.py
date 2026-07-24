"""Document loading, chunking, and a small in-memory cosine vector store.

Kept deliberately transparent: chunks are plain dataclasses and search is a single
NumPy matrix-vector product. This is easy to explain and easy to reason about, which
matters more here than the marginal speed of a dedicated vector database.
"""
from __future__ import annotations

import re
import time
from dataclasses import dataclass
from pathlib import Path

import numpy as np

from .config import CONFIG, DOCS_DIR
from .embeddings import embed, embed_one


@dataclass
class Chunk:
    doc: str          # source filename
    title: str        # first heading in the doc
    text: str         # chunk body
    index: int        # position of the chunk within the store


@dataclass
class Retrieved:
    chunk: Chunk
    score: float


def _approx_tokens(text: str) -> int:
    # Rough heuristic (~4 chars/token). Good enough for sizing chunks.
    return max(1, len(text) // 4)


def _split_paragraphs(text: str) -> list[str]:
    parts = re.split(r"\n\s*\n", text.strip())
    return [p.strip() for p in parts if p.strip()]


def _chunk_document(text: str) -> list[str]:
    """Pack paragraphs into windows of ~CHUNK_TOKENS with CHUNK_OVERLAP carry-over."""
    paragraphs = _split_paragraphs(text)
    chunks: list[str] = []
    current: list[str] = []
    current_tokens = 0

    for para in paragraphs:
        ptokens = _approx_tokens(para)
        if current and current_tokens + ptokens > CONFIG.chunk_tokens:
            chunks.append("\n\n".join(current))
            # Carry the tail of the current window forward as overlap.
            overlap: list[str] = []
            otokens = 0
            for prev in reversed(current):
                otokens += _approx_tokens(prev)
                overlap.insert(0, prev)
                if otokens >= CONFIG.chunk_overlap:
                    break
            current = overlap
            current_tokens = sum(_approx_tokens(p) for p in current)
        current.append(para)
        current_tokens += ptokens

    if current:
        chunks.append("\n\n".join(current))
    return chunks


def _title_of(text: str, fallback: str) -> str:
    for line in text.splitlines():
        if line.startswith("# "):
            return line[2:].strip()
    return fallback


class VectorStore:
    """Builds an in-memory index over the docs directory and serves cosine search."""

    def __init__(self) -> None:
        self.chunks: list[Chunk] = []
        self.matrix: np.ndarray | None = None  # (n_chunks, dim), rows normalised

    def build(self, docs_dir: Path | None = None) -> "VectorStore":
        docs_dir = docs_dir or DOCS_DIR
        files = sorted(Path(docs_dir).glob("*.md"))
        if not files:
            raise RuntimeError(f"No markdown docs found in {docs_dir}")

        texts: list[str] = []
        for f in files:
            raw = f.read_text(encoding="utf-8")
            title = _title_of(raw, f.stem)
            for body in _chunk_document(raw):
                self.chunks.append(
                    Chunk(doc=f.name, title=title, text=body, index=len(self.chunks))
                )
                texts.append(body)

        self.matrix = embed(texts)
        return self

    def search(self, query: str, top_k: int | None = None) -> list[Retrieved]:
        if self.matrix is None:
            raise RuntimeError("VectorStore not built yet.")
        top_k = top_k or CONFIG.top_k
        qvec = embed_one(query)                 # (dim,), normalised
        scores = self.matrix @ qvec             # cosine similarity per chunk
        top = np.argsort(-scores)[:top_k]
        return [Retrieved(chunk=self.chunks[i], score=float(scores[i])) for i in top]

    def timed_search(self, query: str, top_k: int | None = None) -> tuple[list[Retrieved], float]:
        """Same as search but also returns wall-clock retrieval latency in seconds."""
        start = time.perf_counter()
        results = self.search(query, top_k)
        return results, time.perf_counter() - start


def format_context(results: list[Retrieved]) -> str:
    """Render retrieved chunks into a numbered context block for the prompt."""
    blocks = []
    for i, r in enumerate(results, 1):
        blocks.append(f"[{i}] (source: {r.chunk.doc} — {r.chunk.title})\n{r.chunk.text}")
    return "\n\n".join(blocks)
