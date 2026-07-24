"""Run both retrieval paths over the fixed test set and report the four measures:
speed, cost, accuracy, and overall performance.

Usage (from repo root):
    python -m benchmark.run_benchmark
    python -m benchmark.run_benchmark --sim-latency 300     # model remote retrieval
    python -m benchmark.run_benchmark --no-tools --limit 5

Accuracy is graded by the verifier sub-agent against the expected answers.
Results are written to benchmark/results/ as CSV (per query) and JSON (summary).
"""
from __future__ import annotations

import argparse
import csv
import json
import os
import statistics
import time
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
RESULTS = Path(__file__).resolve().parent / "results"
PATHS = ("naive", "stream")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--sim-latency", type=int, default=0,
                    help="Simulated retrieval latency in ms (models remote vector store).")
    ap.add_argument("--no-tools", action="store_true", help="Disable the agent tool step.")
    ap.add_argument("--limit", type=int, default=0, help="Only run the first N questions.")
    ap.add_argument("--delay", type=float, default=12.0,
                    help="Seconds to pause between turns to stay under the free-tier "
                         "tokens-per-minute cap. Does not affect per-turn latency, which "
                         "is measured internally. Lower it if you have a paid tier.")
    ap.add_argument("--model", default="llama-3.1-8b-instant",
                    help="Groq generation model. Defaults to 8b-instant, which fits the "
                         "free-tier daily token budget for a full benchmark run.")
    ap.add_argument("--grader-model", default="openai/gpt-oss-20b",
                    help="Grader model (separate rate-limit bucket from --model).")
    args = ap.parse_args()

    # Must be set BEFORE importing backend (config reads env at import time).
    os.environ["RETRIEVAL_LATENCY_MS"] = str(args.sim_latency)
    os.environ["GROQ_MODEL"] = args.model
    os.environ["GRADER_MODEL"] = args.grader_model

    from backend.config import CONFIG
    from backend.agent import run_turn
    from backend.memory import Session
    from backend.retrieval import VectorStore
    from backend.subagent import grade_answer

    CONFIG.require_key()

    testset = json.loads((Path(__file__).resolve().parent / "testset.json").read_text("utf-8"))
    if args.limit:
        testset = testset[: args.limit]

    print(f"Building vector store… (model={CONFIG.groq_model}, sim_latency={args.sim_latency}ms)")
    store = VectorStore().build()
    print(f"Indexed {len(store.chunks)} chunks. Running {len(testset)} queries x {len(PATHS)} paths.\n")

    # Warmup: one throwaway turn so connection/model cold-start doesn't land on the
    # first timed path and bias the comparison.
    print("Warming up the model connection...")
    _consume(run_turn, Session(session_id="warmup"), store, testset[0], "naive",
             use_tools=not args.no_tools)

    rows: list[dict] = []
    wall_start = time.perf_counter()

    for i, item in enumerate(testset):
        # Alternate which path runs first per question so neither gets a systematic
        # first-call advantage from run-to-run API latency variance.
        order = PATHS if i % 2 == 0 else tuple(reversed(PATHS))
        for path in order:
            session = Session(session_id=f"bench-{item['id']}-{path}")  # fresh: no memory bleed
            metrics, answer, error = _consume(run_turn, session, store, item, path,
                                              use_tools=not args.no_tools)
            if error:
                print(f"  [{path:6}] Q{item['id']:>2} ERROR: {error}")
                rows.append({"id": item["id"], "path": path, "error": error,
                             "score": 0.0, "correct": False})
                continue
            grade = grade_answer(item["question"], answer, item["expected"])
            rows.append({
                "id": item["id"], "path": path, "question": item["question"],
                "ttft_ms": metrics["ttft_ms"], "total_ms": metrics["total_ms"],
                "retrieval_ms": metrics["retrieval_ms"], "tool_ms": metrics["tool_ms"],
                "overlapped": metrics["overlapped"],
                "prompt_tokens": metrics["prompt_tokens"],
                "completion_tokens": metrics["completion_tokens"],
                "total_tokens": metrics["total_tokens"], "calls": metrics["calls"],
                "cost_usd": metrics["cost_usd"], "score": grade.score,
                "correct": grade.correct, "answer": answer,
            })
            print(f"  [{path:6}] Q{item['id']:>2}  ttft={metrics['ttft_ms']:>7.1f}ms  "
                  f"total={metrics['total_ms']:>7.1f}ms  tok={metrics['total_tokens']:>4}  "
                  f"score={grade.score:.1f}")
            if args.delay:
                time.sleep(args.delay)  # pace to respect the TPM cap (excluded from per-turn timing)

    wall = time.perf_counter() - wall_start
    summary = _summarise(rows, wall, args)
    _write_outputs(rows, summary, args)
    _print_summary(summary)


def _consume(run_turn, session, store, item, path, use_tools):
    metrics, answer, error = None, "", None
    try:
        for ev in run_turn(session, store, item["question"], path, use_tools=use_tools):
            if ev["type"] == "done":
                metrics, answer = ev["metrics"], ev["answer"]
            elif ev["type"] == "error":
                error = ev["message"]
    except Exception as exc:  # noqa: BLE001
        error = str(exc)
    return metrics, answer, error


def _agg(values):
    return round(statistics.mean(values), 2) if values else 0.0


def _med(values):
    return round(statistics.median(values), 2) if values else 0.0


def _summarise(rows, wall, args) -> dict:
    out = {"generated_at": datetime.now().isoformat(timespec="seconds"),
           "sim_latency_ms": args.sim_latency, "tools": not args.no_tools,
           "wall_seconds": round(wall, 2), "paths": {}}
    for path in PATHS:
        r = [x for x in rows if x["path"] == path and "error" not in x]
        failures = len([x for x in rows if x["path"] == path and "error" in x])
        out["paths"][path] = {
            "n": len(r), "failures": failures,
            # Median is the headline latency metric: robust to the occasional multi-second
            # spike when a turn hits a free-tier rate limit and retries with backoff.
            "median_ttft_ms": _med([x["ttft_ms"] for x in r]),
            "median_total_ms": _med([x["total_ms"] for x in r]),
            "avg_ttft_ms": _agg([x["ttft_ms"] for x in r]),
            "avg_total_ms": _agg([x["total_ms"] for x in r]),
            "avg_retrieval_ms": _agg([x["retrieval_ms"] for x in r]),
            "avg_total_tokens": _agg([x["total_tokens"] for x in r]),
            "avg_calls": _agg([x["calls"] for x in r]),
            "total_cost_usd": round(sum(x["cost_usd"] for x in r), 6),
            "avg_cost_usd": round(_agg([x["cost_usd"] for x in r]), 6),
            "accuracy": _agg([x["score"] for x in r]),
            "correct_rate": _agg([1.0 if x["correct"] else 0.0 for x in r]),
        }
    return out


def _write_outputs(rows, summary, args) -> None:
    RESULTS.mkdir(exist_ok=True)
    stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
    tag = f"lat{args.sim_latency}"
    csv_path = RESULTS / f"benchmark-{tag}-{stamp}.csv"
    json_path = RESULTS / f"summary-{tag}-{stamp}.json"

    fields = ["id", "path", "ttft_ms", "total_ms", "retrieval_ms", "tool_ms", "overlapped",
              "prompt_tokens", "completion_tokens", "total_tokens", "calls", "cost_usd",
              "score", "correct", "question"]
    with csv_path.open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=fields, extrasaction="ignore")
        w.writeheader()
        for r in rows:
            w.writerow(r)
    json_path.write_text(json.dumps(summary, indent=2), encoding="utf-8")
    print(f"\nWrote {csv_path.name} and {json_path.name} to benchmark/results/")


def _print_summary(summary: dict) -> None:
    n = summary["paths"]["naive"]; s = summary["paths"]["stream"]
    print("\n" + "=" * 66)
    print(f"SUMMARY  (sim_latency={summary['sim_latency_ms']}ms, tools={summary['tools']}, "
          f"wall={summary['wall_seconds']}s)")
    print("=" * 66)
    print(f"{'metric':<22}{'Naive':>14}{'StreamRAG':>14}{'delta':>14}")
    print("-" * 66)
    def line(label, key, unit="", better="lower"):
        nv, sv = n[key], s[key]
        delta = sv - nv
        print(f"{label:<22}{nv:>14}{sv:>14}{delta:>+13.2f}{unit}")
    line("median TTFT (ms)", "median_ttft_ms")
    line("median total (ms)", "median_total_ms")
    line("avg TTFT (ms)", "avg_ttft_ms")
    line("avg total (ms)", "avg_total_ms")
    line("avg retrieval (ms)", "avg_retrieval_ms")
    line("avg tokens", "avg_total_tokens")
    line("avg calls", "avg_calls")
    line("total cost (USD)", "total_cost_usd")
    line("accuracy (0-1)", "accuracy")
    line("correct rate", "correct_rate")
    print(f"{'failures':<22}{n['failures']:>14}{s['failures']:>14}")
    print("=" * 66)


if __name__ == "__main__":
    main()
