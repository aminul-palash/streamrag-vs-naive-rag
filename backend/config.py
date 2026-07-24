"""Central config, loaded from environment (.env)."""
from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

from dotenv import load_dotenv

# Project root = parent of this backend/ package.
ROOT = Path(__file__).resolve().parent.parent
load_dotenv(ROOT / ".env")

DOCS_DIR = ROOT / "data" / "docs"
FRONTEND_DIR = ROOT / "frontend"


@dataclass(frozen=True)
class Config:
    groq_api_key: str = os.getenv("GROQ_API_KEY", "")
    groq_model: str = os.getenv("GROQ_MODEL", "llama-3.3-70b-versatile")
    # Grader/verifier sub-agent model. A smaller, separate model means grading draws on
    # a different rate-limit bucket than the main agent, easing free-tier TPM pressure.
    grader_model: str = os.getenv("GRADER_MODEL", "llama-3.1-8b-instant")
    embed_model: str = os.getenv("EMBED_MODEL", "BAAI/bge-small-en-v1.5")

    top_k: int = int(os.getenv("TOP_K", "4"))
    chunk_tokens: int = int(os.getenv("CHUNK_TOKENS", "220"))
    chunk_overlap: int = int(os.getenv("CHUNK_OVERLAP", "40"))

    # Simulated retrieval latency (ms). Local embedding search takes only a few ms,
    # so on its own the StreamRAG overlap saves almost nothing. Real deployments put
    # the vector store a network hop away (plus optional reranking). This knob models
    # that: it is added to every retrieval, on the critical path for Naive and hidden
    # under concurrent work for StreamRAG. Default 0 = pure local, fully honest.
    retrieval_latency_ms: int = int(os.getenv("RETRIEVAL_LATENCY_MS", "0"))

    memory_token_budget: int = int(os.getenv("MEMORY_TOKEN_BUDGET", "1200"))

    def require_key(self) -> None:
        if not self.groq_api_key:
            raise RuntimeError(
                "GROQ_API_KEY is not set. Copy .env.example to .env and add your key."
            )


CONFIG = Config()
