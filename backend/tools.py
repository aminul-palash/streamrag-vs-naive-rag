"""Agent tools + a small native tool-calling step (Groq is OpenAI-compatible).

One real, working tool is included: a safe arithmetic calculator. The agent decides
whether to call it via function-calling. This keeps the harness honest — the model,
not a hard-coded rule, chooses to use the tool.
"""
from __future__ import annotations

import ast
import operator as op

from .config import CONFIG
from .llm import Usage, _create_with_retry

# --- safe arithmetic evaluator (no eval of arbitrary Python) ---
_OPS = {
    ast.Add: op.add, ast.Sub: op.sub, ast.Mult: op.mul, ast.Div: op.truediv,
    ast.Pow: op.pow, ast.Mod: op.mod, ast.USub: op.neg, ast.FloorDiv: op.floordiv,
}


def _eval(node):
    if isinstance(node, ast.Constant):
        if isinstance(node.value, (int, float)):
            return node.value
        raise ValueError("only numbers allowed")
    if isinstance(node, ast.BinOp):
        return _OPS[type(node.op)](_eval(node.left), _eval(node.right))
    if isinstance(node, ast.UnaryOp):
        return _OPS[type(node.op)](_eval(node.operand))
    raise ValueError("unsupported expression")


def calculator(expression: str) -> str:
    """Evaluate a basic arithmetic expression, e.g. '3 * (2 + 4.5)'."""
    try:
        value = _eval(ast.parse(expression, mode="eval").body)
        return str(value)
    except Exception as exc:  # noqa: BLE001
        return f"error: {exc}"


TOOL_SCHEMAS = [
    {
        "type": "function",
        "function": {
            "name": "calculator",
            "description": "Evaluate an arithmetic expression. Use for any math.",
            "parameters": {
                "type": "object",
                "properties": {
                    "expression": {
                        "type": "string",
                        "description": "Arithmetic expression, e.g. '12.5 * 3 + 1'.",
                    }
                },
                "required": ["expression"],
            },
        },
    }
]

_DISPATCH = {"calculator": calculator}


def run_tool_step(query: str, memory_messages: list[dict]) -> tuple[str | None, Usage]:
    """One tool-calling turn. Returns (tool_result_or_None, usage).

    The model is offered the calculator and decides whether to use it. If it does, we
    run the tool and return a short note the answer step can fold into context. For a
    plain documentation question the model calls nothing and we return None.
    """
    messages = [
        {
            "role": "system",
            "content": (
                "You decide whether a tool is needed to answer the user. "
                "Only call a tool when it clearly helps; otherwise answer normally later."
            ),
        },
        *memory_messages,
        {"role": "user", "content": query},
    ]
    from groq import BadRequestError

    try:
        resp = _create_with_retry(
            model=CONFIG.groq_model,
            messages=messages,
            tools=TOOL_SCHEMAS,
            tool_choice="auto",
            temperature=0.0,
        )
    except BadRequestError as exc:
        # Smaller models sometimes hallucinate a tool name that isn't offered, which
        # Groq rejects with `tool_use_failed`. The tool step still happened (its latency
        # counts toward the overlap), so treat it as "no tool needed" and move on rather
        # than failing the whole turn.
        if "tool_use_failed" in str(exc):
            return None, Usage(calls=1)
        raise
    usage = Usage(
        prompt_tokens=resp.usage.prompt_tokens,
        completion_tokens=resp.usage.completion_tokens,
        calls=1,
    )
    msg = resp.choices[0].message
    calls = getattr(msg, "tool_calls", None)
    if not calls:
        return None, usage

    import json

    notes = []
    for call in calls:
        fn = call.function.name
        try:
            args = json.loads(call.function.arguments or "{}")
        except json.JSONDecodeError:
            args = {}
        if fn in _DISPATCH:
            result = _DISPATCH[fn](**args)
            notes.append(f"{fn}({args}) = {result}")
    return ("\n".join(notes) if notes else None), usage
