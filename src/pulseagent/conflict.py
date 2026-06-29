"""Conflict resolution between short-term batch signals and long-term patterns.

When a freshly-synthesized theme materially disagrees with the stored long-term view of
the "same" theme (e.g. sentiment flips negative->positive, or severity drops sharply),
PulseAgent does NOT silently overwrite history. Instead it enters a ``resolving`` state:
the reconciled theme keeps the new signal but is flagged, and the disagreement is
surfaced for human awareness. This preserves PM trust in the digest over time.
"""
from __future__ import annotations

from dataclasses import dataclass
from difflib import SequenceMatcher
from typing import Sequence

from .logging_config import get_logger
from .models import Severity, Theme

log = get_logger("conflict")

_TITLE_MATCH = 0.6  # title similarity above which two themes are "the same topic"


def _similar(a: str, b: str) -> float:
    return SequenceMatcher(None, a.lower(), b.lower()).ratio()


def _sev_rank(s: Severity) -> int:
    return list(Severity).index(s)


@dataclass(slots=True)
class ConflictResolution:
    themes: list[Theme]
    resolving: bool
    notes: list[str]


class ConflictResolver:
    def __init__(self, sentiment_flip_resolves: bool = True) -> None:
        self._flip_resolves = sentiment_flip_resolves

    def reconcile(self, new_themes: Sequence[Theme],
                  prior_themes: Sequence[Theme]) -> ConflictResolution:
        notes: list[str] = []
        resolving = False
        for nt in new_themes:
            match = max(prior_themes, key=lambda pt: _similar(nt.title, pt.title),
                        default=None)
            if match is None or _similar(nt.title, match.title) < _TITLE_MATCH:
                continue
            sentiment_flip = (self._flip_resolves and nt.sentiment != match.sentiment
                              and "neutral" not in (nt.sentiment.value, match.sentiment.value))
            severity_drop = _sev_rank(match.severity) - _sev_rank(nt.severity) >= 2
            if sentiment_flip or severity_drop:
                resolving = True
                reason = ("sentiment flip" if sentiment_flip else "severity drop")
                note = (f"'{nt.title}': {reason} vs long-term view "
                        f"({match.sentiment.value}/{match.severity.value} -> "
                        f"{nt.sentiment.value}/{nt.severity.value}); reconciled, not overwritten")
                notes.append(note)
                log.warning("conflict resolving: %s", note)
                # Reconcile conservatively: keep the more severe of the two views.
                if _sev_rank(match.severity) > _sev_rank(nt.severity):
                    nt.severity = match.severity
                nt.summary = f"[resolving] {nt.summary}"
        return ConflictResolution(themes=list(new_themes), resolving=resolving, notes=notes)
