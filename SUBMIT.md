# Submission Guide

## Checklist (from the assignment)

- [ ] Public GitHub repo (code + README + benchmark steps)
- [ ] Video, 5 minutes or less
- [ ] Benchmark write-up in the repo ([BENCHMARK.md](BENCHMARK.md)) — done
- [ ] Repo runs from a clean checkout — verified

---

## Part 1 — Push to GitHub

### 1. Install Git (not installed on this machine)

Download: https://git-scm.com/download/win → install with defaults → **close and reopen** the terminal.
Verify:

```powershell
git --version
```

### 2. Confirm `.env` will NOT be committed

`.gitignore` already excludes `.env`. Double-check your key is not staged:

```powershell
git init
git add -A
git status        # confirm .env is NOT listed
```

If `.env` appears, stop and fix `.gitignore` before continuing.

### 3. First commit

```powershell
git config user.name "Your Name"
git config user.email "you@example.com"
git commit -m "Naive RAG vs StreamRAG: agent, benchmark, full-stack app"
```

### 4. Create the repo and push

- Go to https://github.com/new → name it → **Public** → do NOT add README/gitignore → Create.
- Then:

```powershell
git branch -M main
git remote add origin https://github.com/<you>/<repo>.git
git push -u origin main
```

### 5. Verify

Open the repo URL. Confirm: `backend/`, `frontend/`, `data/docs/`, `benchmark/results/` (with CSV/JSON), README.md, BENCHMARK.md are all there, and `.env` is NOT.

---

## Part 2 — Record the video (≤5 min)

Tool: OBS Studio (free) or Windows Game Bar (`Win+G`). Record screen + mic.

Before recording: start the app so it's ready.

```powershell
.\run.ps1
```

Optionally set `RETRIEVAL_LATENCY_MS=300` in `.env` and restart, so the StreamRAG gap is visible live.

### Script (target times)

**0:00–0:30 — Intro**
Name, background, one line on the task.

**0:30–1:30 — The idea**
Naive RAG = retrieve → generate (sequential). StreamRAG = run retrieval in parallel with the
agent's tool step. Same answer, only timing differs. Show the two code blocks in
[backend/agent.py](backend/agent.py).

**1:30–3:00 — Demo**
Browser, ask a question, "Compare both". Point at the metrics: TTFT, retrieval (hidden),
tokens, calls. Show the sources. Mention the harness: tool, memory, compression, sub-agent.

**3:00–4:15 — Benchmark**
Show BENCHMARK.md tables. Say the finding plainly:
- Local retrieval → tie (nothing to hide).
- 300ms retrieval → StreamRAG faster, but below theory.
- Saving = min(retrieval, tool-step). Accuracy and cost identical by design.

**4:15–5:00 — Honesty + next steps**
What's not done: no partial-query streaming (needs voice), no Rust piece, 10/15 questions
(free-tier limit), 300ms result within noise. What I'd do next: isolate noise vs overlap with
a mocked-LLM micro-benchmark; move to a remote vector DB where StreamRAG actually pays off.

### One-sentence thesis (say it on camera)
"StreamRAG trades complexity for latency — a tie when retrieval is fast, a modest win when
it's slow, and its ceiling is however much agent work you have to hide retrieval behind."

### Tips
- Test mic first.
- One take is fine; don't over-edit.
- Talk about your thinking, not line-by-line code.
- If you hit a rate limit live, say so — it's an honest part of the story.
