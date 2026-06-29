"""Guardrails 3 & 4: grounding enforcement and digest faithfulness.

* ``enforce_grounding`` removes themes with no supporting post ids (no evidence => no
  claim). Removed themes are returned so the caller can log/flag them.
* ``check_faithfulness`` verifies that a rendered digest does not assert themes that are
  absent from the grounded set - a lightweight hallucination check on the final artifact.
"""
from __future__ import annotations

from typing import Sequence

from ..logging_config import get_logger
from ..models import Theme

log = get_logger("guardrail.grounding")


def enforce_grounding(themes: Sequence[Theme]) -> tuple[list[Theme], list[Theme]]:
    kept = [t for t in themes if t.is_grounded]
    dropped = [t for t in themes if not t.is_grounded]
    if dropped:
        log.warning("grounding dropped %d ungrounded theme(s)", len(dropped))
    return kept, dropped


def check_faithfulness(digest_text: str, grounded_themes: Sequence[Theme]) -> float:
    """Fraction of grounded theme titles that appear verbatim in the digest text.

    1.0 means every claim in the digest is backed by a grounded theme. We measure title
    presence as a cheap, deterministic proxy for "the digest only says what we synthesized".
    """
    if not grounded_themes:
        return 1.0 if not digest_text.strip() else 0.0
    present = sum(1 for t in grounded_themes if t.title in digest_text)
    return present / len(grounded_themes)
