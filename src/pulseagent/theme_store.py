"""Durable store of previously published themes.

Used by the conflict resolver to compare the current batch against long-term patterns.
A simple JSON file is sufficient and keeps the demo dependency-free; the interface is
small enough to back with a table or the vector store's metadata later.
"""
from __future__ import annotations

import json
from pathlib import Path

from .logging_config import get_logger
from .models import Sentiment, Severity, Theme

log = get_logger("theme_store")


class ThemeStore:
    def __init__(self, path: str) -> None:
        self._path = Path(path)

    def load(self) -> list[Theme]:
        if not self._path.exists():
            return []
        try:
            rows = json.loads(self._path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            log.warning("theme store unreadable; treating as empty")
            return []
        return [Theme(
            id=r["id"], title=r["title"], summary=r.get("summary", ""),
            sentiment=Sentiment(r.get("sentiment", "neutral")),
            severity=Severity(r.get("severity", "low")),
            supporting_post_ids=r.get("supporting_post_ids", []),
            frequency=r.get("frequency", 0), is_emerging=r.get("is_emerging", False),
            confidence=r.get("confidence", 0.0), keywords=r.get("keywords", []),
        ) for r in rows]

    def save(self, themes: list[Theme]) -> None:
        self._path.parent.mkdir(parents=True, exist_ok=True)
        rows = [{
            "id": t.id, "title": t.title, "summary": t.summary,
            "sentiment": t.sentiment.value, "severity": t.severity.value,
            "supporting_post_ids": t.supporting_post_ids, "frequency": t.frequency,
            "is_emerging": t.is_emerging, "confidence": t.confidence, "keywords": t.keywords,
        } for t in themes]
        self._path.write_text(json.dumps(rows, indent=2), encoding="utf-8")
        log.info("persisted %d themes to %s", len(themes), self._path)
