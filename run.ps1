# One-command local run (Windows PowerShell).
#   .\run.ps1            # start the app at http://localhost:8000
#   .\run.ps1 -Bench     # run the benchmark instead
#   .\run.ps1 -Bench -SimLatency 300   # benchmark with simulated remote-retrieval latency
param(
    [switch]$Bench,
    [int]$SimLatency = 0
)

$ErrorActionPreference = "Stop"

if (-not (Test-Path ".venv")) {
    Write-Host "Creating virtual environment..." -ForegroundColor Cyan
    python -m venv .venv
}

Write-Host "Installing dependencies..." -ForegroundColor Cyan
.\.venv\Scripts\python.exe -m pip install --quiet --upgrade pip
.\.venv\Scripts\python.exe -m pip install --quiet --only-binary :all: -r requirements.txt

if (-not (Test-Path ".env")) {
    Write-Host "WARNING: .env not found. Copy .env.example to .env and add your GROQ_API_KEY." -ForegroundColor Yellow
}

if ($Bench) {
    Write-Host "Running benchmark (sim-latency=$SimLatency ms)..." -ForegroundColor Green
    .\.venv\Scripts\python.exe -m benchmark.run_benchmark --sim-latency $SimLatency
} else {
    Write-Host "Starting server at http://localhost:8000 ..." -ForegroundColor Green
    .\.venv\Scripts\python.exe -m uvicorn backend.app:app --host 0.0.0.0 --port 8000
}
