"""FastAPI app: serves the single-page frontend and streams both retrieval paths."""
from __future__ import annotations

import asyncio
import json
import sys
from contextlib import asynccontextmanager

from fastapi import FastAPI, Query
from fastapi.responses import FileResponse, Response, StreamingResponse
from fastapi.staticfiles import StaticFiles

from .config import CONFIG, FRONTEND_DIR
from .agent import run_turn
from .embeddings import warm_up
from .memory import SessionStore
from .retrieval import VectorStore

STORE = VectorStore()
SESSIONS = SessionStore()


def _ignore_client_disconnect(loop, context) -> None:
    """Windows' Proactor loop logs a ConnectionResetError when an SSE client hangs up.

    The browser closes the EventSource as soon as the answer finishes, which is normal
    and happens after the response was fully delivered. Swallow just that error and
    defer everything else to the default handler.
    """
    if isinstance(context.get("exception"), ConnectionResetError):
        return
    loop.default_exception_handler(context)


@asynccontextmanager
async def lifespan(app: FastAPI):
    if sys.platform == "win32":
        asyncio.get_running_loop().set_exception_handler(_ignore_client_disconnect)
    warm_up()          # download/load the embedding model once
    STORE.build()      # chunk + embed the docs corpus
    yield


app = FastAPI(title="Naive RAG vs StreamRAG", lifespan=lifespan)


def _sse(event: dict) -> str:
    return f"data: {json.dumps(event)}\n\n"


@app.get("/api/health")
def health() -> dict:
    return {
        "ok": True,
        "has_key": bool(CONFIG.groq_api_key),
        "model": CONFIG.groq_model,
        "chunks": len(STORE.chunks),
        "retrieval_latency_ms": CONFIG.retrieval_latency_ms,
    }


@app.get("/api/chat")
def chat(
    q: str = Query(..., description="User query"),
    path: str = Query("naive", pattern="^(naive|stream)$"),
    session_id: str = Query("default"),
    tools: bool = Query(True),
    verify: bool = Query(False),
) -> StreamingResponse:
    session = SESSIONS.get(f"{session_id}:{path}")

    def gen():
        try:
            for event in run_turn(session, STORE, q, path, use_tools=tools, verify=verify):
                yield _sse(event)
        except Exception as exc:  # noqa: BLE001
            yield _sse({"type": "error", "message": str(exc)})

    return StreamingResponse(
        gen(),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )


# --- static frontend ---
app.mount("/static", StaticFiles(directory=str(FRONTEND_DIR)), name="static")


@app.get("/")
def index() -> FileResponse:
    return FileResponse(str(FRONTEND_DIR / "index.html"))


@app.get("/favicon.ico", include_in_schema=False)
def favicon() -> Response:
    # No icon shipped; answer explicitly so the browser stops logging a 404.
    return Response(status_code=204)
