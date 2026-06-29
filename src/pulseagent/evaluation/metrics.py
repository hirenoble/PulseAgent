"""Metric implementations.

Each is a pure function so it can be unit-tested in isolation and reused in offline eval
harnesses. ``pm_rated_usefulness`` has no automatic implementation (it is a human label);
the evaluator reads it from an annotation file when present.
"""
from __future__ import annotations

from typing import Sequence

from ..models import Chunk, RetrievedChunk, Theme


def _kw(theme: Theme) -> set[str]:
    return set(theme.keywords)


def theme_coherence(themes: Sequence[Theme]) -> float:
    """1 - mean inter-theme keyword overlap (distinct themes => high coherence)."""
    if len(themes) < 2:
        return 1.0 if themes else 0.0
    sims, pairs = 0.0, 0
    for i in range(len(themes)):
        for j in range(i + 1, len(themes)):
            a, b = _kw(themes[i]), _kw(themes[j])
            if a or b:
                sims += len(a & b) / len(a | b)
                pairs += 1
    return round(1.0 - (sims / pairs if pairs else 0.0), 4)


def coverage(themes: Sequence[Theme], all_post_ids: set[str]) -> float:
    if not all_post_ids:
        return 0.0
    covered = {pid for t in themes for pid in t.supporting_post_ids}
    return round(len(covered & all_post_ids) / len(all_post_ids), 4)


def source_grounding(themes: Sequence[Theme]) -> float:
    if not themes:
        return 0.0
    return round(sum(1 for t in themes if t.is_grounded) / len(themes), 4)


def emerging_theme_recall(themes: Sequence[Theme], seeded_emerging_keywords: Sequence[str]) -> float:
    """Fraction of known small/emerging signals the system surfaced.

    Matching is stem-tolerant (bidirectional substring) so e.g. a seeded ``unauthorized``
    is credited against a surfaced ``unauthorize``.
    """
    if not seeded_emerging_keywords:
        return 1.0
    surfaced = {kw.lower() for t in themes for kw in t.keywords}
    hits = 0
    for seed in seeded_emerging_keywords:
        s = seed.lower()
        if any(s in surf or surf in s for surf in surfaced):
            hits += 1
    return round(hits / len(seeded_emerging_keywords), 4)


def retrieval_relevance(retrieved: Sequence[RetrievedChunk], k: int = 8) -> float:
    """Mean similarity of the top-k retrieved chunks (a precision@k style proxy).

    Averaging only the best k avoids diluting the score with the long tail of weak
    matches that any broad query returns.
    """
    if not retrieved:
        return 0.0
    top = sorted(retrieved, key=lambda r: r.score, reverse=True)[:k]
    return round(sum(r.score for r in top) / len(top), 4)
