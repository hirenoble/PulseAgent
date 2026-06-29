"""Deterministic, dependency-free LLM used by the demo profile and tests.

It is *not* a language model: it returns a fixed acknowledgement for ``complete`` and an
empty object for ``complete_json``. Real synthesis intelligence in the demo lives in the
heuristic synthesis model; this client exists so code paths that expect an ``LLMClient``
(e.g. an optional narrative summarizer) have something to call offline.
"""
from __future__ import annotations

from typing import Any


class MockLLM:
    def complete(self, system: str, user: str, *, max_tokens: int = 1024,
                 temperature: float = 0.2) -> str:
        return "[mock-llm] deterministic response"

    def complete_json(self, system: str, user: str, *, max_tokens: int = 1024) -> Any:
        return {}
