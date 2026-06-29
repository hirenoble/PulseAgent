"""Guardrail 6: outbound content moderation.

Filters abusive/sensitive phrases from anything PulseAgent emits. The blocklist here is
intentionally minimal and illustrative; ``moderate`` is the single seam to replace with a
managed moderation API in production.
"""
from __future__ import annotations

from ..constants import MODERATION_BLOCKLIST, REDACTION_TOKEN


def moderate(text: str) -> tuple[str, bool]:
    """Return (clean_text, was_modified)."""
    cleaned = text
    modified = False
    low = cleaned.lower()
    for phrase in MODERATION_BLOCKLIST:
        idx = low.find(phrase)
        while idx != -1:
            cleaned = cleaned[:idx] + REDACTION_TOKEN + cleaned[idx + len(phrase):]
            low = cleaned.lower()
            modified = True
            idx = low.find(phrase)
    return cleaned, modified
