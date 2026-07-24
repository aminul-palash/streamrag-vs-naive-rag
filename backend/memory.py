"""Conversation memory with context compression.

Each session keeps a running list of turns. When the estimated token size of the
history crosses MEMORY_TOKEN_BUDGET, the oldest turns are folded into a rolling
summary by an LLM call, and only recent turns are kept verbatim. This keeps the
context sent to the model bounded no matter how long the conversation gets.
"""
from __future__ import annotations

from dataclasses import dataclass, field

from .config import CONFIG
from .llm import Usage, complete


def approx_tokens(text: str) -> int:
    return max(1, len(text) // 4)


@dataclass
class Turn:
    role: str  # "user" | "assistant"
    content: str


@dataclass
class Session:
    session_id: str
    turns: list[Turn] = field(default_factory=list)
    summary: str = ""  # rolling summary of compressed older turns

    # --- keep last N turns verbatim; older ones get summarised ---
    keep_recent: int = 4

    def add_user(self, text: str) -> None:
        self.turns.append(Turn("user", text))

    def add_assistant(self, text: str) -> None:
        self.turns.append(Turn("assistant", text))

    def _history_tokens(self) -> int:
        total = approx_tokens(self.summary)
        for t in self.turns:
            total += approx_tokens(t.content)
        return total

    def maybe_compress(self) -> Usage | None:
        """If over budget, summarise all but the most recent turns. Returns LLM usage."""
        if self._history_tokens() <= CONFIG.memory_token_budget:
            return None
        if len(self.turns) <= self.keep_recent:
            return None

        older = self.turns[: -self.keep_recent]
        recent = self.turns[-self.keep_recent :]
        transcript = "\n".join(f"{t.role}: {t.content}" for t in older)

        prompt = [
            {
                "role": "system",
                "content": (
                    "You compress conversation history. Produce a concise summary that "
                    "preserves facts, decisions, names, and any user preferences needed "
                    "to continue the conversation. Keep it under 120 words."
                ),
            },
            {
                "role": "user",
                "content": (
                    (f"Existing summary:\n{self.summary}\n\n" if self.summary else "")
                    + f"New turns to fold in:\n{transcript}"
                ),
            },
        ]
        new_summary, usage = complete(prompt, temperature=0.0)
        self.summary = new_summary.strip()
        self.turns = recent
        return usage

    def as_messages(self) -> list[dict]:
        """Render memory as chat messages: rolling summary first, then recent turns."""
        msgs: list[dict] = []
        if self.summary:
            msgs.append(
                {"role": "system", "content": f"Conversation so far (summary):\n{self.summary}"}
            )
        for t in self.turns:
            msgs.append({"role": t.role, "content": t.content})
        return msgs


class SessionStore:
    """In-memory session registry (fine for a single-process demo)."""

    def __init__(self) -> None:
        self._sessions: dict[str, Session] = {}

    def get(self, session_id: str) -> Session:
        if session_id not in self._sessions:
            self._sessions[session_id] = Session(session_id=session_id)
        return self._sessions[session_id]
