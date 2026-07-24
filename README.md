# Naive RAG vs StreamRAG

Benchmark results and analysis: [BENCHMARK.md](BENCHMARK.md)

## Requirements

- Python 3.11+ (tested 3.13)
- Groq API key: https://console.groq.com → API Keys

## Setup

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install --upgrade pip
.\.venv\Scripts\python.exe -m pip install --only-binary :all: -r requirements.txt
copy .env.example .env
```

macOS / Linux:

```bash
python3 -m venv .venv
./.venv/bin/python -m pip install --upgrade pip
./.venv/bin/python -m pip install -r requirements.txt
cp .env.example .env
```

Set `GROQ_API_KEY=gsk_...` in `.env`. Everything else has defaults.

## Run

```powershell
.\.venv\Scripts\python.exe -m uvicorn backend.app:app --host 127.0.0.1 --port 8000
```

Or `.\run.ps1` (Windows) / `./run.sh` (macOS, Linux).

Open http://localhost:8000

First start takes ~20-30s (embedding model download, then cached).

## Benchmark

```powershell
.\.venv\Scripts\python.exe -m benchmark.run_benchmark --sim-latency 0   --limit 10 --delay 18
.\.venv\Scripts\python.exe -m benchmark.run_benchmark --sim-latency 300 --limit 10 --delay 18
```

Output: `benchmark/results/*.csv` and `*.json`, plus a printed table.

| Flag | Default | Purpose |
|---|---|---|
| `--sim-latency` | `0` | Added retrieval latency in ms (simulates remote vector store) |
| `--limit` | `0` (all 15) | Number of test questions |
| `--delay` | `12.0` | Seconds between turns (free-tier TPM cap) |
| `--model` | `llama-3.1-8b-instant` | Generation model |
| `--grader-model` | `openai/gpt-oss-20b` | Grader (separate rate-limit bucket) |
| `--no-tools` | off | Disable the agent tool step |

## Docker

```bash
docker build -t streamrag .
docker run -e GROQ_API_KEY=gsk_... -p 8000:8000 streamrag
```

## Endpoints

| Method | Path | Purpose |
|---|---|---|
| GET | `/` | Frontend |
| GET | `/api/health` | Status, model, chunk count |
| GET | `/api/chat` | SSE stream |

`/api/chat` params:

```
q=<question>            required
path=naive|stream       default naive
session_id=<string>     default "default"
tools=true|false        default true
verify=true|false       default false
```

## Config (`.env`)

| Variable | Default | Purpose |
|---|---|---|
| `GROQ_API_KEY` | — | Required |
| `GROQ_MODEL` | `llama-3.3-70b-versatile` | App generation model |
| `GRADER_MODEL` | `llama-3.1-8b-instant` | Verifier/grader sub-agent |
| `EMBED_MODEL` | `BAAI/bge-small-en-v1.5` | Local embedding model |
| `TOP_K` | `4` | Chunks retrieved per query |
| `CHUNK_TOKENS` | `220` | Chunk size |
| `CHUNK_OVERLAP` | `40` | Chunk overlap |
| `RETRIEVAL_LATENCY_MS` | `0` | Simulated retrieval latency |
| `MEMORY_TOKEN_BUDGET` | `1200` | Compression trigger |

## Layout

```
backend/     agent, retrieval, memory, tools, sub-agent, LLM, FastAPI app
frontend/    single-page UI (HTML + JS + SSE)
data/docs/   FastAPI docs corpus (markdown)
benchmark/   test set, runner, results
```

Add documents: drop `.md` files into `data/docs/`, restart. Index rebuilds on startup.

## Verify install

```powershell
.\.venv\Scripts\python.exe -c "import sys; sys.path.insert(0,'.'); from backend.retrieval import VectorStore; s=VectorStore().build(); print('chunks:', len(s.chunks)); print(s.search('swagger ui docs path')[0].chunk.doc)"
```

Expected: `chunks: 32` and `02-interactive-docs.md`

## Troubleshooting

| Error | Fix |
|---|---|
| `CERTIFICATE_VERIFY_FAILED` | AV/proxy TLS interception. `truststore` handles it; confirm installed: `pip install truststore` |
| `Microsoft Visual C++ 14.0 required` | Install with wheels only: `pip install --only-binary :all: -r requirements.txt` |
| `429 tokens per minute (TPM)` | Raise `--delay` (e.g. `25`) |
| `429 tokens per day (TPD)` | Daily cap hit. Switch `--model` or wait for reset |
| `400 tool_use_failed` | Handled automatically, no action |
| `GROQ_API_KEY is not set` | `.env` missing or key not set |
| `No markdown docs found` | Run from repo root, not `backend/` |
| `[Errno 10048] bind` | Port 8000 busy. Use `--port 8001` |
