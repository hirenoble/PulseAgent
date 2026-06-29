"""Anthropic-backed LLM client (production).

The ``anthropic`` SDK is imported lazily so the package imports cleanly in the offline
demo profile where the dependency is not installed.
"""
from __future__ import annotations

from typing import Any

from ..logging_config import get_logger
from .base import extract_json

log = get_logger("llm.anthropic")


class AnthropicLLM:
    def __init__(self, api_key: str, model: str = "claude-sonnet-4-6") -> None:
        try:
            import anthropic  # type: ignore
        except ImportError as exc:  # pragma: no cover - exercised only in production
            raise ImportError(
                "The 'anthropic' package is required for the Anthropic LLM provider. "
                "Install it with `pip install anthropic`."
            ) from exc
        self._client = anthropic.Anthropic(api_key=api_key)
        self._model = model

    def complete(self, system: str, user: str, *, max_tokens: int = 1024,
                 temperature: float = 0.2) -> str:
        resp = self._client.messages.create(
            model=self._model, max_tokens=max_tokens, temperature=temperature,
            system=system, messages=[{"role": "user", "content": user}],
        )
        return "".join(block.text for block in resp.content if block.type == "text")

    def complete_json(self, system: str, user: str, *, max_tokens: int = 1024) -> Any:
        text = self.complete(
            system + "\n\nRespond with valid JSON only. No prose, no code fences.",
            user, max_tokens=max_tokens, temperature=0.0,
        )
        return extract_json(text)
