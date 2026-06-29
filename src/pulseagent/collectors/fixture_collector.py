"""Reads sample posts from JSON fixtures (demo/tests).

Fixture format: a JSON list of objects with keys ``source, author_handle, text,
created_at (ISO8601), url, score``. Missing fields default sensibly.
"""
from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path

from ..exceptions import CollectorError
from ..logging_config import get_logger
from ..models import Post, Source

log = get_logger("collector.fixture")


class FixtureCollector:
    def __init__(self, fixture_path: str) -> None:
        self._path = Path(fixture_path)

    def collect(self, limit: int = 200) -> list[Post]:
        files = sorted(self._path.glob("*posts*.json")) if self._path.is_dir() else [self._path]
        if not files:
            raise CollectorError(f"no fixture files found under {self._path}")
        posts: list[Post] = []
        for fp in files:
            try:
                rows = json.loads(fp.read_text(encoding="utf-8"))
            except (OSError, json.JSONDecodeError) as exc:
                raise CollectorError(f"failed to read fixture {fp}: {exc}") from exc
            for row in rows:
                created = row.get("created_at")
                dt = datetime.fromisoformat(created) if created else datetime.now(timezone.utc)
                if dt.tzinfo is None:
                    dt = dt.replace(tzinfo=timezone.utc)
                posts.append(Post.make(
                    source=Source(row.get("source", "fixture")),
                    author_handle=row.get("author_handle", "unknown"),
                    text=row.get("text", ""), created_at=dt,
                    url=row.get("url", ""), score=int(row.get("score", 0)),
                    id=row.get("id"),
                ))
        log.info("collected %d fixture posts from %d file(s)", len(posts), len(files))
        return posts[:limit]
