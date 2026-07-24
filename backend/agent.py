"""Agent orchestration and the two retrieval paths.

A "turn" is a synchronous generator of event dicts (FastAPI streams it over SSE).
Both paths share the same agent harness — memory, context compression, an optional
tool step, and an optional grounding sub-agent — and the same document store and
model. The ONLY difference is *when* retrieval happens relative to the tool step:

    Naive     : tool step -> retrieve -> generate        (retrieval on critical path)
    StreamRAG : retrieve || tool step -> generate         (retrieval overlapped/hidden)

Because StreamRAG overlaps retrieval only with work that must happen anyway (the tool
step) and still waits for retrieval before generating, its grounding is identical to
Naive — it never generates before the facts are present. The win is wall-clock time and
time-to-first-token, and it grows with retrieval latency (see RETRIEVAL_LATENCY_MS).
"""
from __future__ import annotations

import time
from concurrent.futures import ThreadPoolExecutor
from typing import Iterator

from .config import CONFIG
from .llm import StreamResult, Usage, stream_chat
from .memory import Session
from .retrieval import Retrieved, VectorStore, format_context
from .subagent import verify_grounding
from .tools import run_tool_step

_EXECUTOR = ThreadPoolExecutor(max_workers=4)

SYSTEM_PROMPT = (
    "You are a helpful assistant answering questions about the FastAPI web framework. "
    "Answer using ONLY the provided context. If the answer is not in the context, say "
    "you don't know. Be concise and precise. Cite sources inline like [1], [2] matching "
    "the numbered context blocks."
)


def _retrieve(store: VectorStore, query: str) -> tuple[list[Retrieved], float]:
    """Retrieve with optional simulated latency (models a remote vector store)."""
    start = time.perf_counter()
    results = store.search(query)
    if CONFIG.retrieval_latency_ms:
        time.sleep(CONFIG.retrieval_latency_ms / 1000.0)
    return results, time.perf_counter() - start


def _build_messages(session: Session, query: str, context: str,
                    tool_note: str | None) -> list[dict]:
    msgs = [{"role": "system", "content": SYSTEM_PROMPT}]
    msgs.extend(session.as_messages())  # memory: summary + recent turns
    user = f"Context:\n{context}\n\nQuestion: {query}"
    if tool_note:
        user += f"\n\nTool results:\n{tool_note}"
    msgs.append({"role": "user", "content": user})
    return msgs


def _sources_payload(results: list[Retrieved]) -> list[dict]:
    return [
        {"n": i, "doc": r.chunk.doc, "title": r.chunk.title, "score": round(r.score, 3)}
        for i, r in enumerate(results, 1)
    ]


def run_turn(session: Session, store: VectorStore, query: str, path: str,
             use_tools: bool = True, verify: bool = False) -> Iterator[dict]:
    """Run one turn along `path` ('naive' | 'stream'), yielding SSE event dicts."""
    if path not in ("naive", "stream"):
        raise ValueError("path must be 'naive' or 'stream'")

    t0 = time.perf_counter()
    usage = Usage()
    tool_ms = 0.0
    retrieval_ms = 0.0
    overlapped = False

    yield {"type": "meta", "path": path}

    # --- retrieval + tool step, ordered by path ---
    if path == "stream":
        # Kick off retrieval concurrently; it runs while the tool step is thinking.
        future = _EXECUTOR.submit(_retrieve, store, query)
        tool_note = None
        if use_tools:
            ts = time.perf_counter()
            tool_note, tool_usage = run_tool_step(query, session.as_messages())
            tool_ms = (time.perf_counter() - ts) * 1000
            usage.add(tool_usage)
        results, retrieval_s = future.result()  # already done or wait the remainder
        retrieval_ms = retrieval_s * 1000
        overlapped = True
    else:  # naive — strictly sequential
        tool_note = None
        if use_tools:
            ts = time.perf_counter()
            tool_note, tool_usage = run_tool_step(query, session.as_messages())
            tool_ms = (time.perf_counter() - ts) * 1000
            usage.add(tool_usage)
        results, retrieval_s = _retrieve(store, query)
        retrieval_ms = retrieval_s * 1000

    context = format_context(results)
    yield {
        "type": "retrieval",
        "latency_ms": round(retrieval_ms, 1),
        "overlapped": overlapped,
        "sources": _sources_payload(results),
    }

    # --- generation (streamed) ---
    messages = _build_messages(session, query, context, tool_note)
    result = StreamResult()
    ttft_ms = None
    for delta in stream_chat(messages, result):
        if ttft_ms is None:
            ttft_ms = (time.perf_counter() - t0) * 1000
            yield {"type": "ttft", "ttft_ms": round(ttft_ms, 1)}
        yield {"type": "token", "text": delta}
    usage.add(result.usage)

    # --- optional grounding sub-agent ---
    grounding = None
    if verify:
        grade = verify_grounding(result.text, context)
        usage.add(grade.usage)
        grounding = {"score": grade.score, "reason": grade.reason}
        yield {"type": "verify", **grounding}

    # --- persist memory + compress if over budget ---
    session.add_user(query)
    session.add_assistant(result.text)
    compress_usage = session.maybe_compress()
    if compress_usage:
        usage.add(compress_usage)

    total_ms = (time.perf_counter() - t0) * 1000
    yield {
        "type": "done",
        "metrics": {
            "path": path,
            "ttft_ms": round(ttft_ms or total_ms, 1),
            "total_ms": round(total_ms, 1),
            "retrieval_ms": round(retrieval_ms, 1),
            "tool_ms": round(tool_ms, 1),
            "overlapped": overlapped,
            "prompt_tokens": usage.prompt_tokens,
            "completion_tokens": usage.completion_tokens,
            "total_tokens": usage.total_tokens,
            "calls": usage.calls,
            "cost_usd": round(usage.cost_usd, 6),
            "compressed": compress_usage is not None,
            "grounding": grounding,
        },
        "answer": result.text,
    }
