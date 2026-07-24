"""Groq chat wrapper: streaming generation with real token-usage capture.

Groq is OpenAI-compatible, so we get a final usage chunk when we ask for it via
`stream_options={"include_usage": True}`. That lets us report *actual* prompt and
completion tokens rather than estimates.
"""
from __future__ import annotations

import time
from dataclasses import dataclass, field
from functools import lru_cache
from typing import Iterator

from .config import CONFIG

# Approximate Groq pricing (USD per 1M tokens) for llama-3.3-70b-versatile.
# Used only for a rough per-query cost estimate; adjust to match current pricing.
PRICE_IN_PER_M = 0.59
PRICE_OUT_PER_M = 0.79


@dataclass
class Usage:
    prompt_tokens: int = 0
    completion_tokens: int = 0
    calls: int = 0

    def add(self, other: "Usage") -> None:
        self.prompt_tokens += other.prompt_tokens
        self.completion_tokens += other.completion_tokens
        self.calls += other.calls

    @property
    def total_tokens(self) -> int:
        return self.prompt_tokens + self.completion_tokens

    @property
    def cost_usd(self) -> float:
        return (
            self.prompt_tokens / 1_000_000 * PRICE_IN_PER_M
            + self.completion_tokens / 1_000_000 * PRICE_OUT_PER_M
        )


@dataclass
class StreamResult:
    """Collects the streamed text and usage as it arrives."""
    text: str = ""
    usage: Usage = field(default_factory=Usage)


@lru_cache(maxsize=1)
def _client():
    from groq import Groq

    CONFIG.require_key()
    return Groq(api_key=CONFIG.groq_api_key)


def _create_with_retry(**kwargs):
    """Call chat.completions.create with backoff on rate-limit (429) errors.

    The free Groq tier has a tokens-per-minute cap; under load a 429 is expected.
    We retry a few times so a benchmark run completes instead of failing hard.
    Retries happen before the caller starts its latency timer's critical section
    where possible, so a throttled turn is delayed rather than mis-measured.
    """
    from groq import RateLimitError

    last_exc = None
    for attempt in range(6):
        try:
            return _client().chat.completions.create(**kwargs)
        except RateLimitError as exc:  # noqa: PERF203
            last_exc = exc
            time.sleep(min(2.0 * (attempt + 1), 10.0))
    raise last_exc


def stream_chat(messages: list[dict], result: StreamResult, model: str | None = None,
                temperature: float = 0.2) -> Iterator[str]:
    """Yield text deltas from Groq, recording usage into `result` when it arrives.

    `result.text` accumulates the full answer; `result.usage` gets one call plus the
    real token counts from the final usage chunk.
    """
    stream = _create_with_retry(
        model=model or CONFIG.groq_model,
        messages=messages,
        temperature=temperature,
        stream=True,
        # Ask Groq for a final usage chunk (OpenAI-compatible). Passed via extra_body
        # because the SDK doesn't expose stream_options as a typed parameter.
        extra_body={"stream_options": {"include_usage": True}},
    )
    result.usage.calls += 1
    for chunk in stream:
        if chunk.choices:
            delta = chunk.choices[0].delta.content or ""
            if delta:
                result.text += delta
                yield delta
        if getattr(chunk, "usage", None):
            result.usage.prompt_tokens += chunk.usage.prompt_tokens
            result.usage.completion_tokens += chunk.usage.completion_tokens


def complete(messages: list[dict], model: str | None = None,
             temperature: float = 0.2) -> tuple[str, Usage]:
    """Non-streaming completion — used by tools/sub-agents that need a full answer."""
    resp = _create_with_retry(
        model=model or CONFIG.groq_model,
        messages=messages,
        temperature=temperature,
    )
    usage = Usage(
        prompt_tokens=resp.usage.prompt_tokens,
        completion_tokens=resp.usage.completion_tokens,
        calls=1,
    )
    return resp.choices[0].message.content or "", usage
