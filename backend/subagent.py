"""A delegated sub-agent: the grounding verifier / grader.

The main agent delegates a focused task to this sub-agent — checking whether an answer
is actually supported by the retrieved context. The same sub-agent is reused by the
benchmark to score answers against expected answers, so one component serves both the
live app (optional verification) and the offline evaluation.
"""
from __future__ import annotations

import json
from dataclasses import dataclass

from .config import CONFIG
from .llm import Usage, complete


@dataclass
class Grade:
    score: float          # 0.0 - 1.0
    correct: bool         # score >= 0.5
    reason: str
    usage: Usage


def _parse_json(text: str) -> dict:
    text = text.strip()
    if text.startswith("```"):
        text = text.strip("`")
        text = text[text.find("{") : text.rfind("}") + 1]
    try:
        return json.loads(text)
    except Exception:  # noqa: BLE001
        start, end = text.find("{"), text.rfind("}")
        if start != -1 and end != -1:
            try:
                return json.loads(text[start : end + 1])
            except Exception:  # noqa: BLE001
                pass
    return {}


def grade_answer(question: str, answer: str, expected: str) -> Grade:
    """Score an answer against an expected answer (used by the benchmark)."""
    messages = [
        {
            "role": "system",
            "content": (
                "You are a strict grader. Compare the CANDIDATE answer to the EXPECTED "
                "answer for the QUESTION. Judge factual agreement, not wording. "
                'Respond ONLY as JSON: {"score": 0.0-1.0, "reason": "..."}. '
                "Use 1.0 for fully correct, 0.5 for partially correct, 0.0 for wrong."
            ),
        },
        {
            "role": "user",
            "content": (
                f"QUESTION: {question}\n\nEXPECTED: {expected}\n\nCANDIDATE: {answer}"
            ),
        },
    ]
    raw, usage = complete(messages, model=CONFIG.grader_model, temperature=0.0)
    data = _parse_json(raw)
    score = float(data.get("score", 0.0))
    score = min(1.0, max(0.0, score))
    return Grade(score=score, correct=score >= 0.5,
                 reason=str(data.get("reason", "")), usage=usage)


def verify_grounding(answer: str, context: str) -> Grade:
    """Check whether the answer is supported by the retrieved context (live use)."""
    messages = [
        {
            "role": "system",
            "content": (
                "You verify grounding. Decide whether the ANSWER is supported by the "
                'CONTEXT. Respond ONLY as JSON: {"score": 0.0-1.0, "reason": "..."} '
                "where 1.0 means fully supported and 0.0 means unsupported/hallucinated."
            ),
        },
        {"role": "user", "content": f"CONTEXT:\n{context}\n\nANSWER:\n{answer}"},
    ]
    raw, usage = complete(messages, model=CONFIG.grader_model, temperature=0.0)
    data = _parse_json(raw)
    score = min(1.0, max(0.0, float(data.get("score", 0.0))))
    return Grade(score=score, correct=score >= 0.5,
                 reason=str(data.get("reason", "")), usage=usage)
