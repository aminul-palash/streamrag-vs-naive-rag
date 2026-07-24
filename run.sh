#!/usr/bin/env bash
# One-command local run (macOS / Linux).
#   ./run.sh            # start the app at http://localhost:8000
#   ./run.sh bench      # run the benchmark
#   ./run.sh bench 300  # benchmark with simulated remote-retrieval latency (ms)
set -e

if [ ! -d ".venv" ]; then
  echo "Creating virtual environment..."
  python3 -m venv .venv
fi

echo "Installing dependencies..."
./.venv/bin/python -m pip install --quiet --upgrade pip
./.venv/bin/python -m pip install --quiet -r requirements.txt

if [ ! -f ".env" ]; then
  echo "WARNING: .env not found. Copy .env.example to .env and add your GROQ_API_KEY."
fi

if [ "$1" = "bench" ]; then
  echo "Running benchmark (sim-latency=${2:-0} ms)..."
  ./.venv/bin/python -m benchmark.run_benchmark --sim-latency "${2:-0}"
else
  echo "Starting server at http://localhost:8000 ..."
  ./.venv/bin/python -m uvicorn backend.app:app --host 0.0.0.0 --port 8000
fi
