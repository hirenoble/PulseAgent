"""LLM client protocol.

A minimal surface: free-form completion plus a JSON-constrained completion used by the
real synthesis model. Keeping the protocol small makes mock/real parity trivial.
"""
from __future__ import annotations

import json
from typing import Any, Protocol, runtime_checkable


@runtime_checkable
class LLMClient(Protocol):
    def complete(self, system: str, user: str, *, max_tokens: int = 1024,
                 temperature: float = 0.2) -> str:
        ...

    def complete_json(self, system: str, user: str, *, max_tokens: int = 1024) -> Any:
        ...


def extract_json(text: str) -> Any:
    """Best-effort JSON extraction tolerant of code fences / surrounding prose."""
    text = text.strip()
    if text.startswith("```"):
        text = text.split("```", 2)[1]
        if text.lstrip().lower().startswith("json"):
            text = text.lstrip()[4:]
    start = min((i for i in (text.find("{"), text.find("[")) if i != -1), default=-1)
    if start == -1:
        raise ValueError("no JSON object found in model output")
    end = max(text.rfind("}"), text.rfind("]"))
    return json.loads(text[start:end + 1])
