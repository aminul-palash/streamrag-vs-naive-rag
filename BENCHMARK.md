# Benchmark: Naive RAG vs StreamRAG

## What I compared

Same agent, same corpus, same model on both paths. Only difference is when retrieval runs.

| | Naive | StreamRAG |
|---|---|---|
| Order | tool step → retrieve → generate | retrieve ∥ tool step → generate |
| Retrieval on critical path | yes | no |
| Waits for retrieval before generating | yes | yes |

I overlap retrieval only with the tool step, not with generation. So StreamRAG never emits a
token before the facts arrive — grounding is identical to Naive by construction, and the
only thing that can change is latency.

## How each path works ([backend/agent.py](backend/agent.py))

Every turn runs three steps: **tool step** (an LLM call that decides if a tool is needed),
**retrieve** (cosine search over the doc chunks), **generate** (stream the answer). The paths
differ only in the order of the first two.

**Naive — strictly sequential:**

```python
tool_note = run_tool_step(query)     # blocks ~300-600ms
results   = retrieve(query)          # blocks ~300ms (with sim-latency)
generate(context=results)
```

Retrieval starts only after the tool step returns. Time before generation = tool + retrieve.

**StreamRAG — retrieval runs concurrently with the tool step:**

```python
future    = EXECUTOR.submit(retrieve, query)   # starts immediately, in a thread
tool_note = run_tool_step(query)               # runs while retrieval is in flight
results   = future.result()                    # already done, or wait the remainder
generate(context=results)
```

Retrieval and the tool step overlap. By the time the tool step returns, retrieval is already
done, so time before generation = max(tool, retrieve) instead of tool + retrieve.

The one real difference is `EXECUTOR.submit(retrieve)` *before* the tool step vs calling
`retrieve()` *after* it. Both still wait for `results` before generating, which is why the
answer content is identical and only timing changes.

Saving = (tool + retrieve) − max(tool, retrieve) = **min(tool_step_time, retrieval_latency)**.

## Setup

- **Corpus:** 12 markdown files of FastAPI docs → 32 chunks
- **Embeddings:** `BAAI/bge-small-en-v1.5` local via fastembed; NumPy cosine search
- **Model:** `llama-3.1-8b-instant` (Groq); grader `openai/gpt-oss-20b` (separate rate-limit bucket)
- **Test set:** 15 questions with expected answers written before building; ran the first 10
- **Controls:** fresh session per query, alternating path order, warmup turn, 18s pacing

## What I measured

| Dimension | Metric |
|---|---|
| Speed | TTFT, total response time |
| Cost | Prompt/completion tokens, call count, USD (from Groq's real usage field) |
| Accuracy | 0–1 score vs expected answer, graded by the sub-agent |
| Performance | Throughput, failures |

Median is the headline latency metric. Free-tier rate-limit retries produce 6–30s outliers
that are rate limiting, not inference — one outlier shifts a 10-sample mean by seconds.

## Results

### Local retrieval (~9ms)

| Metric | Naive | StreamRAG | Δ |
|---|---|---|---|
| median TTFT (ms) | 602.8 | 627.0 | +24.2 |
| median total (ms) | 752.9 | 741.0 | −11.9 |
| avg retrieval (ms) | 8.3 | 9.2 | +0.9 |
| avg tokens | 2106 | 2100 | −6 |
| avg calls | 2 | 2 | 0 |
| cost (USD) | 0.01283 | 0.01278 | −0.00005 |
| accuracy | 1.00 | 1.00 | 0 |
| failures | 0 | 0 | 0 |

Tie. Retrieval is ~9ms, so there is nothing to hide; the ±24ms spread is API jitter.

### Simulated remote retrieval (300ms)

| Metric | Naive | StreamRAG | Δ |
|---|---|---|---|
| median TTFT (ms) | 951.5 | 888.0 | **−63.5** |
| median total (ms) | 1208.8 | 1122.9 | **−86.0** |
| avg retrieval (ms) | 307.8 | 308.5 | +0.7 |
| avg tokens | 2114 | 2098 | −16 |
| cost (USD) | 0.01289 | 0.01277 | −0.00012 |
| accuracy | 1.00 | 1.00 | 0 |
| failures | 0 | 0 | 0 |

StreamRAG wins on both medians, but by ~1/4 of what theory predicts.

## What I found

**The saving is bounded:**

```
saving = min(retrieval_latency, concurrent_agent_work)
```

Retrieval can only hide behind work that must happen anyway and before generation. Here that
is the tool step (~300–600ms), so that is the ceiling — not the retrieval latency.

**Measured 64ms instead of ~300ms.** I did not isolate the cause. Two candidates:
1. Noise — free-tier per-call latency varies ±400ms, comparable to the effect. Per-question
   data supports this: Q5/Q7/Q8/Q9 show StreamRAG 300–480ms faster, Q1/Q3/Q4 show it slower.
2. Imperfect overlap in my implementation.

Separating them needs a mocked-LLM micro-benchmark or a paid tier with more samples. I chose
not to spend more free-tier quota. Honest statement: direction confirmed, magnitude within
noise at this sample size.

**Accuracy and cost are ties, by design.** Both paths retrieve identical chunks (verified —
identical prompt token counts per question) and both wait for retrieval before generating.
Same call count, same tokens. StreamRAG buys latency, not accuracy or money.

## Conclusion

**Use Naive RAG** when retrieval is fast (local or in-process). At ~9ms the benefit is
unmeasurable and the concurrency is added complexity for nothing.

**Use StreamRAG** when retrieval is slow — remote vector DB, reranking, large corpus — and
there is real pre-generation agent work to hide it behind. If the agent has no tool or
planning step, there is nothing to overlap with and StreamRAG degenerates into Naive.

The full StreamRAG idea — retrieving on a partial query before the user finishes speaking —
needs a streaming/voice interface. I implemented the safe text variant, which caps the upside.

## Reproduce

```powershell
python -m benchmark.run_benchmark --sim-latency 0   --limit 10 --delay 18
python -m benchmark.run_benchmark --sim-latency 300 --limit 10 --delay 18
```

Outputs in `benchmark/results/` (per-query CSV + summary JSON). Raw results from these runs
are committed.

Note: `llama-3.3-70b-versatile` has a 100k tokens/day free cap that two full runs exhaust —
hence the 8b default. Raise `--delay` if rate-limit retries inflate the means.
